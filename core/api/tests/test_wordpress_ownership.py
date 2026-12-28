"""Run the actual WordPress verification plugin against local in-memory WordPress stubs."""

import shutil
import subprocess
from pathlib import Path

import pytest

PHP = shutil.which("php")
pytestmark = pytest.mark.skipif(PHP is None, reason="PHP CLI is not installed")

# Each test runs in a fresh process. Use exceptions for wp_die and redirects so that a
# premature exit, missing check or PHP warning cannot be confused with a test passing.
WORDPRESS = r"""<?php
define('ABSPATH', __DIR__);
define('MINUTE_IN_SECONDS', 60);
define('PROOF_TRANSIENT', 'mdhaps_ownership_v1');

function expect($ok, $reason) {
    if (!$ok) throw new RuntimeException($reason);
}
set_error_handler(function ($severity, $message, $file, $line) {
    throw new ErrorException($message, 0, $severity, $file, $line);
});

class WP_REST_Server { const READABLE = 'GET'; }
class WP_REST_Response {
    public $data, $status, $headers;
    public function __construct($data, $status, $headers) {
        $this->data = $data;
        $this->status = $status;
        $this->headers = $headers;
    }
}
class Redirect extends Exception {}
class WPError extends Exception {}

function add_action($event, $callback) {
    $GLOBALS['actions'][$event] = $callback;
}
function register_deactivation_hook($file, $callback) {
    expect(realpath($file) === realpath('app/api/mdhaps-ownership.php'), 'Wrong plugin');
    $GLOBALS['deactivate'] = $callback;
}
function add_options_page($title, $menu, $cap, $slug, $callback) {
    expect($cap === 'manage_options' && $slug === 'mdhaps-ownership', 'Unsafe settings page');
    $GLOBALS['settings'] = $callback;
}
function register_rest_route($namespace, $path, $route) {
    expect($namespace . $path === 'mdhaps/v1/ownership', 'Unexpected route');
    expect($route['methods'] === 'GET', 'Only public GET is allowed');
    expect($route['permission_callback'] === '__return_true', 'Proof must be public');
    $GLOBALS['read'] = $route['callback'];
}
function current_user_can($cap) {
    expect($cap === 'manage_options', 'Wrong capability');
    return $GLOBALS['admin'];
}
function wp_die($reason, $title, $args) {
    throw new WPError($reason, $args['response']);
}
function check_admin_referer($key) {
    expect($key === PROOF_TRANSIENT, 'Wrong nonce key');
    if (!$GLOBALS['nonce']) throw new WPError('Invalid nonce', 403);
}
function wp_nonce_field($key) {
    expect($key === PROOF_TRANSIENT, 'Wrong nonce field');
    echo 'test-nonce-field';
}
function set_transient($key, $record, $ttl) {
    expect($key === PROOF_TRANSIENT && $ttl === 900, 'Expected a 15-minute transient');
    if (!$GLOBALS['writable']) return false;
    $GLOBALS['db'][$key] = $record;
    return true;
}
function get_transient($key) { return $GLOBALS['db'][$key] ?? false; }
function delete_transient($key) { unset($GLOBALS['db'][$key]); }
function wp_safe_redirect($url) { throw new Redirect($url); }
function admin_url($url) { return $url; }
function esc_url($url) { return $url; }

function invoke($callback, $status) {
    try {
        $callback();
        throw new RuntimeException('No redirect or failure');
    } catch (Redirect $e) {
        expect($status === 302, 'Unexpected success');
        expect($e->getMessage() === 'options-general.php?page=mdhaps-ownership', 'Bad redirect');
    } catch (WPError $e) {
        expect($e->getCode() === $status, 'Wrong status for ' . $e->getMessage());
    }
}
function expect_proof($token) {
    $response = call_user_func($GLOBALS['read']);
    expect(strpos($response->headers['Cache-Control'], 'no-store') !== false, 'Cacheable proof');
    expect(strpos($response->headers['X-Robots-Tag'], 'noindex') !== false, 'Indexable proof');
    expect($response->status === ($token === null ? 404 : 200), 'Unexpected REST status');
    expect($response->data === ($token === null ? null : ['proof' => $token]), 'Wrong public data');
}

require 'app/api/mdhaps-ownership.php';
$actions['admin_menu']();
$actions['rest_api_init']();
expect(!isset($actions['admin_post_nopriv_mdhaps_ownership']), 'Anonymous write handler');
$save = $actions['admin_post_mdhaps_ownership'];
$admin = $nonce = $writable = true;
$token = str_repeat('A', 41) . '_-';
$db = [];
$_SERVER['REQUEST_METHOD'] = 'POST';
$_POST = ['proof' => $token, 'operation' => 'publish'];
$_GET = ['proof' => str_repeat('B', 43)];
$_REQUEST = $_GET;
expect_proof(null);
"""


def run_plugin(scenario: str) -> None:
    assert PHP is not None
    result = subprocess.run(
        [PHP, "-n", "-d", "allow_url_fopen=0", "-d", "allow_url_include=0"],
        cwd=Path(__file__).resolve().parents[1],
        input=WORDPRESS + scenario + '\necho "plugin-check-ok";\n',
        text=True,
        capture_output=True,
        timeout=10,
    )
    assert (result.returncode, result.stdout, result.stderr) == (0, "plugin-check-ok", ""), (
        result.stdout + result.stderr
    )


def test_admin_only_post_with_nonce() -> None:
    run_plugin(
        r"""
$admin = false;
invoke($settings, 403);
invoke($save, 403);
$admin = true;
$nonce = false;
invoke($save, 403);
$nonce = true;
$_SERVER['REQUEST_METHOD'] = 'GET';
invoke($save, 405);
expect($db === [], 'Unauthorised write');
expect_proof(null);
"""
    )


def test_only_valid_codes_can_be_published() -> None:
    run_plugin(
        r"""
foreach (['', substr($token, 1), $token . 'a', [$token], $token . "\n",
          str_repeat('A', 42) . '<'] as $bad) {
    $_POST['proof'] = $bad;
    invoke($save, 400);
}
$_POST = ['proof' => $token, 'operation' => 'unexpected'];
invoke($save, 400);
$_POST['operation'] = 'publish';
$writable = false;
invoke($save, 500);
expect($db === [], 'Invalid input was stored');
expect_proof(null);
"""
    )


def test_public_proof_is_exact_temporary_and_never_echoed_in_settings() -> None:
    run_plugin(
        r"""
$before = time();
invoke($save, 302);
$expires = $db[PROOF_TRANSIENT]['expires'];
expect($expires >= $before + 900 && $expires <= time() + 900, 'Invalid TTL');
expect_proof($token);
ob_start();
$settings();
$html = ob_get_clean();
expect(strpos($html, 'test-nonce-field') !== false, 'Missing nonce');
expect(strpos($html, $token) === false, 'Code echoed in settings');

$_POST['proof'] = str_repeat('C', 43);
invoke($save, 302);
$_POST = [];
expect_proof(str_repeat('C', 43));
$db[PROOF_TRANSIENT]['expires'] = time() - 1;
expect_proof(null);
$db[PROOF_TRANSIENT] = ['expires' => time() + 900, 'proof' => 'malformed'];
expect_proof(null);
"""
    )


def test_revocation_requires_permission_and_deactivation_removes_proof() -> None:
    run_plugin(
        r"""
invoke($save, 302);
$_POST = ['operation' => 'revoke'];
$admin = false;
invoke($save, 403);
$admin = true;
$nonce = false;
invoke($save, 403);
expect_proof($token);
$nonce = true;
invoke($save, 302);
expect($db === [], 'Revocation did not delete the transient');
expect_proof(null);
$_POST = ['proof' => $token, 'operation' => 'publish'];
invoke($save, 302);
expect_proof($token);
$deactivate();
expect($db === [], 'Deactivation did not delete the transient');
expect_proof(null);
"""
    )
