<?php
if (!isset($site)) {
    http_response_code(404);
    exit;
}
?>
<footer class="wrap"><a class="brand" href="index.php">BitSkim<span class="version"><?= site_escape($site['version']) ?></span></a><p><a href="<?= site_escape($site['url']) ?>">bitskim.retrocs.org</a></p><a href="<?= site_escape($site['repository']) ?>">GitHub ↗</a><a href="<?= $isHome ? '#support' : 'index.php#support' ?>">Support</a><a href="release-notes.php">Release notes ↗</a></footer>
<script src="assets/site.js?v=<?= substr(hash_file('sha256', __DIR__ . '/../assets/site.js'), 0, 12) ?>" defer></script>
<script src="assets/connection-guide.js?v=<?= substr(hash_file('sha256', __DIR__ . '/../assets/connection-guide.js'), 0, 12) ?>" defer></script>
</body></html>
