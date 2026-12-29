<?php
// Local export of public data only, on a disposable installation seeded by wordpress_seed.php.
if (PHP_SAPI !== 'cli' || getenv('MDHAPS_FIXTURE') !== 'wordpress-lab') {
    exit(1);
}
$_SERVER['HTTP_HOST'] = 'wp-fixture.test';
$_SERVER['REQUEST_URI'] = '/';
require '/var/www/html/wp-load.php';
if (home_url() !== 'https://wp-fixture.test') {
    throw new Exception('Unexpected WordPress fixture');
}
$uploads = wp_upload_dir();
$files = [];
for ($i = 1; $i <= 12; $i++) {
    $name = "sample-$i.png";
    $files[$uploads['url'] . '/' . $name] =
        base64_encode(file_get_contents($uploads['path'] . '/' . $name));
}
echo wp_json_encode(['wordpress' => $wp_version, 'files' => $files]) . "\n";
foreach (['post', 'page'] as $kind) {
    $last = 0;
    do {
        $rows = $wpdb->get_results($wpdb->prepare(
            "SELECT ID, post_title, post_name, post_content, guid FROM $wpdb->posts
            WHERE ID > %d AND post_type = %s AND post_status = 'publish'
            AND post_password = '' ORDER BY ID LIMIT 500", $last, $kind
        ));
        foreach ($rows as $row) {
            $last = intval($row->ID);
            // This fixture seeds guid with the permalink. Do not assume this for user sites.
            echo wp_json_encode([
                'id' => $last, 'type' => $kind, 'status' => 'publish',
                'slug' => $row->post_name, 'link' => $row->guid,
                'title' => ['rendered' => $row->post_title],
                'content' => ['rendered' => $row->post_content, 'protected' => false],
            ], JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES) . "\n";
        }
    } while (count($rows) === 500);
}
