<?php
// Only the disposable CLI fixture may install and seed the database.
if (PHP_SAPI !== 'cli' || getenv('MDHAPS_FIXTURE') !== 'wordpress-lab') {
    exit(1);
}
define('WP_INSTALLING', true);
$_SERVER['HTTP_HOST'] = 'wp-fixture.test';
$_SERVER['REQUEST_URI'] = '/';
require '/var/www/html/wp-load.php';
require_once ABSPATH . 'wp-admin/includes/upgrade.php';

if (is_blog_installed()) {
    throw new Exception('Refusing to change an existing installation');
}
add_filter('pre_wp_mail', '__return_true');
wp_install('Fixture', 'labadmin', 'labadmin@wp-fixture.test', true, '', wp_generate_password(48));
wp_installing(false);
wp_set_current_user(1);
foreach (get_posts(['post_type' => ['page', 'post'], 'post_status' => 'any']) as $post) {
    wp_delete_post($post->ID, true);
}
update_option('permalink_structure', '/%postname%/');
$wp_rewrite->init();
flush_rewrite_rules(true);
update_option('active_plugins', ['mdhaps-ownership.php']);
update_option('uploads_use_yearmonth_folders', 0);

$counts = ['post' => intval(getenv('LAB_POSTS')), 'page' => intval(getenv('LAB_PAGES'))];
$uploads = wp_upload_dir();
$files = [];
for ($i = 1; $i <= 12; $i++) {
    $name = "sample-$i.png";
    $filename = $uploads['path'] . '/' . $name;
    $image = imagecreatetruecolor(24, 24);
    imagefill($image, 0, 0, imagecolorallocate($image, 18*$i, 90, 55));
    imagepng($image, $filename);
    $files[$i] = wp_insert_attachment([
        'post_title' => "Sample $i", 'post_status' => 'inherit',
        'post_mime_type' => 'image/png', 'guid' => $uploads['url'] . '/' . $name
    ], $filename);
}

function lab_slug($type, $n) {
    return sprintf('%s-%05d', $type, $n);
}

// Batch insert synthetic rows to keep preparation time separate from API timings.
// The importer always reads the real WordPress REST API and rendered HTML.
$now = current_time('mysql', 1);
foreach ($counts as $type => $total) {
    $batch = [];
    for ($n = 1; $n <= $total; $n++) {
        $slug = lab_slug($type, $n);
        $other = $type === 'page' ? 'post' : 'page';
        $next = $n === $total ? lab_slug($other, 1) : lab_slug($type, $n + 1);
        $html = '<p>Материал ' . $n . ' · <a href="' . home_url("/$next/") . '">Next</a></p>';
        if ($n <= count($files)) {
            $html .= '<p><img src="' . $uploads['url'] . '/sample-' . $n . '.png" alt="Photo ' . $n . '"></p>';
        }
        if ($n === 3 && $type === 'page') {
            $html .= '<p><img src="' . $uploads['url'] . '/absent.png" alt="Missing"></p>';
        }
        $batch[] = $wpdb->prepare(
            "(1,%s,%s,%s,%s,'','publish','closed','closed',%s,'','',%s,%s,'',%s,%s)",
            $now, $now, $html, "Demo $slug", $slug, $now, $now, home_url("/$slug/"), $type
        );
        if (count($batch) === 100 || $n === $total) {
            $result = $wpdb->query(
                "INSERT INTO $wpdb->posts (post_author,post_date,post_date_gmt,post_content,post_title,
                 post_excerpt,post_status,comment_status,ping_status,post_name,to_ping,pinged,
                 post_modified,post_modified_gmt,post_content_filtered,guid,post_type) VALUES "
                . implode(',', $batch)
            );
            if ($result !== count($batch)) {
                throw new Exception('Fixture insert failed');
            }
            $batch = [];
        }
    }
    $first = get_page_by_path(lab_slug($type, 1), OBJECT, $type);
    update_post_meta($first->ID, '_thumbnail_id', $files[1]);
}
wp_cache_flush();
echo json_encode(['version' => $wp_version, 'counts' => $counts, 'files' => count($files)]) . "\n";
