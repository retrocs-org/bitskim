<?php
declare(strict_types=1);

function bitskim_release_status(array $catalog): void {
    $success = $catalog['freshness']['last_success'] ?? null;
    echo '<div class="release-status"><p>';
    if ($success !== null) {
        echo 'Release data last fetched successfully <time datetime="'.gmdate('c',$success).'">'.gmdate('j M Y, H:i',$success).' UTC</time>.';
        if (!empty($catalog['freshness']['fetch_failed'])) echo ' GitHub could not be refreshed; these are the last known published downloads.';
    } else echo 'Live release data is unavailable. The client list uses the known 0.2 release; verify newer versions on GitHub.';
    echo '</p><p><a href="'.bitskim_release_escape($catalog['release_url']).'">Latest stable release'.($catalog['release_version'] !== null ? ' · '.bitskim_release_escape($catalog['release_version']) : '').'</a> · <a href="https://github.com/retrocs-org/bitskim/releases">All releases</a></p>';
    if (count($catalog['history'] ?? []) > 1) {
        echo '<details><summary>Previous stable releases</summary><ul>';
        foreach (array_slice($catalog['history'],1,5) as $release) echo '<li><a href="'.bitskim_release_escape($release['url']).'">'.bitskim_release_escape($release['version']).'</a> · '.bitskim_release_escape(substr($release['published_at'],0,10)).'</li>';
        echo '</ul></details>';
    }
    ?>
<details class="checksum-guide"><summary>Verify a download with SHA-256</summary>
<p>Download the package and its matching <code>.sha256</code> file from the same release. Calculate the package hash and compare the full 64 characters with the checksum file. Matching hashes detect a damaged download; they do not independently establish who published it.</p>
<p>Replace <code>PACKAGE</code> below with your downloaded filename, keeping the quotes.</p>
<p>macOS</p><pre><code>shasum -a 256 "PACKAGE"</code></pre>
<p>Linux</p><pre><code>sha256sum "PACKAGE"</code></pre>
<p>Windows PowerShell</p><pre><code>Get-FileHash -Algorithm SHA256 -LiteralPath "PACKAGE"</code></pre>
</details>
<?php if (isset($catalog['release_version']) && version_compare(ltrim($catalog['release_version'], 'vV'), '0.3', '>=')): ?>
<details class="next-release"><summary>Version 0.3 highlights</summary><p>Destination previews, saved favorites, reviewed support reports, connection guidance and Amiga AmiNotis notifications. Windows 3.x has passed isolated WfW 3.11 checks; the source-only classic Mac prototype still needs native validation. See the release notes for platform limits.</p></details>
<?php else: ?>
<details class="next-release"><summary>Next release · 0.3 in development</summary><p>The unreleased 0.3 work includes recovery and connection guidance, previewed support reports, folder preflight and website improvements. Windows 3.x has passed isolated WfW 3.11 checks; the classic Mac prototype still needs native validation and remains source-only. Final release checks remain; use the published version shown on each download card.</p></details>
<?php endif; ?>
</div>
<?php }
