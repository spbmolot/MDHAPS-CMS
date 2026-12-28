<?php
/**
 * Plugin Name: MDHAPS Ownership
 * Description: Confirm control of this site for an authorised MDHAPS migration.
 * Version: 1.0.0
 * Author: MDHAPS Team
 * License: MIT
 */

defined('ABSPATH') || exit;

final class MDHAPS_Ownership {
    private const TRANSIENT = 'mdhaps_ownership_v1';
    private const TTL = 15 * MINUTE_IN_SECONDS;

    public static function menu() {
        add_options_page('MDHAPS', 'MDHAPS', 'manage_options', 'mdhaps-ownership', [self::class, 'settings']);
    }

    private static function require_admin() {
        if (!current_user_can('manage_options')) {
            wp_die('Access denied.', '', ['response' => 403]);
        }
    }

    private static function active_proof() {
        $record = get_transient(self::TRANSIENT);
        if (!is_array($record) || !isset($record['proof'], $record['expires'])
            || !is_int($record['expires']) || $record['expires'] <= time()
            || !is_string($record['proof']) || !preg_match('/\A[A-Za-z0-9_-]{43}\z/', $record['proof'])) {
            return null;
        }
        return $record['proof'];
    }

    public static function settings() {
        self::require_admin();
        ?>
        <div class="wrap">
            <h1>MDHAPS</h1>
            <p>Only publish a code for a migration you initiated and authorised.
                This makes the code public for 15 minutes. Never enter passwords or API keys.</p>
            <?php if (self::active_proof() !== null) : ?>
                <p><strong>A verification code is active.</strong> Revoke it when the migration finishes.</p>
            <?php endif; ?>
            <form method="post" action="<?php echo esc_url(admin_url('admin-post.php')); ?>">
                <input type="hidden" name="action" value="mdhaps_ownership">
                <?php wp_nonce_field(self::TRANSIENT); ?>
                <p><label for="mdhaps-proof">MDHAPS verification code</label>
                    <input type="text" id="mdhaps-proof" name="proof" class="regular-text"
                           autocomplete="off" maxlength="43" pattern="[A-Za-z0-9_\-]{43}" required>
                </p>
                <button type="submit" class="button button-primary" name="operation" value="publish">
                    Publish for 15 minutes
                </button>
                <button type="submit" class="button" name="operation" value="revoke" formnovalidate>
                    Revoke
                </button>
            </form>
        </div>
        <?php
    }

    public static function save() {
        self::require_admin();
        if (($_SERVER['REQUEST_METHOD'] ?? '') !== 'POST') {
            wp_die('POST required.', '', ['response' => 405]);
        }
        check_admin_referer(self::TRANSIENT);
        $operation = $_POST['operation'] ?? '';
        if ($operation === 'revoke') {
            self::revoke();
        } elseif ($operation === 'publish') {
            $code = $_POST['proof'] ?? null;
            if (!is_string($code) || !preg_match('/\A[A-Za-z0-9_-]{43}\z/', $code)) {
                wp_die('Invalid verification code.', '', ['response' => 400]);
            }
            $record = ['proof' => $code, 'expires' => time() + self::TTL];
            set_transient(self::TRANSIENT, $record, self::TTL);
            if (self::active_proof() !== $code) {
                wp_die('Unable to publish the code.', '', ['response' => 500]);
            }
        } else {
            wp_die('Invalid operation.', '', ['response' => 400]);
        }
        wp_safe_redirect(admin_url('options-general.php?page=mdhaps-ownership'));
        exit;
    }

    public static function revoke() {
        delete_transient(self::TRANSIENT);
    }

    public static function routes() {
        register_rest_route('mdhaps/v1', '/ownership', [
            'methods' => WP_REST_Server::READABLE,
            'permission_callback' => '__return_true',
            'callback' => [self::class, 'read'],
        ]);
    }

    public static function read() {
        $code = self::active_proof();
        // Return only the server-side transient. Never echo URL or request parameters.
        return new WP_REST_Response(
            $code === null ? null : ['proof' => $code],
            $code === null ? 404 : 200,
            [
                'Cache-Control' => 'private, no-store, no-cache, must-revalidate, max-age=0',
                'Pragma' => 'no-cache',
                'X-Robots-Tag' => 'noindex, nofollow',
            ]
        );
    }
}

add_action('admin_menu', [MDHAPS_Ownership::class, 'menu']);
add_action('admin_post_mdhaps_ownership', [MDHAPS_Ownership::class, 'save']);
add_action('rest_api_init', [MDHAPS_Ownership::class, 'routes']);
register_deactivation_hook(__FILE__, [MDHAPS_Ownership::class, 'revoke']);
