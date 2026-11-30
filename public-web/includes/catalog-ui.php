<?php
declare(strict_types=1);

/* The chooser is an alternate view of assets already validated by releases.php. */
function bitskim_chooser_choices(array $catalog): array {
    $specs = [
        'mac-dmg' => ['macos','arm64','macOS disk image','macOS 13+, Apple silicon. Both clients need a reachable IPv4 connection.'],
        'windows-setup' => ['windows','x64','Windows installer','Windows 10/11 x64. Allow BitSkim through the firewall on your trusted LAN.'],
        'windows16-setup' => ['win16','8086','Windows 3.x setup ZIP','Windows 3.1/3.11 with Winsock 1.1. WfW 3.11/TCP-IP32 tested; other stacks and hardware need validation. ASCII DOS 8.3 and plaintext.'],
        'windows-classic' => ['windows-classic','x86','Windows Classic ZIP','32-bit x86 and an installed Winsock stack; see platform validation before using. Plaintext connections.'],
        'linux-arm64' => ['linux','arm64','Linux arm64 desktop + CLI','GTK desktop requires the documented runtime libraries; use the CLI package for a headless system.'],
        'linux-x86_64' => ['linux','x64','Linux x86-64 desktop + CLI','GTK desktop requires the documented runtime libraries; use the CLI package for a headless system.'],
        'linux-cli-arm64' => ['linux','arm64','Linux arm64 CLI','Headless client; reachable IPv4 and a trusted local network.'],
        'linux-cli-x86_64' => ['linux','x64','Linux x86-64 CLI','Headless client; reachable IPv4 and a trusted local network.'],
        'amiga-lha' => ['amiga','68000','AmigaOS LHA','AmigaOS 3.x, 640×256 Workbench, and a TCP/IP stack exposing bsdsocket.library v4. Plaintext connections.'],
        'atari-sting' => ['atari','68000','Atari TOS / STinG','A working STinG setup and network driver. Plaintext connections; review platform validation.'],
        'atari-mintnet' => ['atari','68000','Atari / MiNTNet','A working MiNTNet socket stack. Plaintext connections; review platform validation.'],
        'atari-mintnet060' => ['atari','68060','Atari 68060 / MiNTNet','68060 CPU and MiNTNet. Plaintext connections; review platform validation.'],
        'riscos-arm2' => ['riscos','arm2','RISC OS / ARM2','RISC OS 3.x and Internet sockets. Plaintext connections; review platform validation.'],
        'riscos-strongarm' => ['riscos','strongarm','RISC OS / StrongARM','RISC OS 3.x, StrongARM and Internet sockets. Plaintext connections; review platform validation.'],
        'dos-zip' => ['dos','8086','DOS / mTCP','DOS, a working packet driver and configured mTCP networking. ASCII DOS 8.3 paths; plaintext connections.'],
    ];
    $choices = [];
    foreach ($specs as $id => [$os,$cpu,$label,$requirements]) {
        if (!isset($catalog['clients'][$id])) continue;
        $choices[] = ['os'=>$os, 'cpu'=>$cpu, 'label'=>$label, 'requirements'=>$requirements] + $catalog['clients'][$id];
    }
    return $choices;
}

function bitskim_chooser(array $catalog): void { ?>
<div class="client-chooser" data-chooser hidden>
<h3>Choose your client</h3>
<p>Select your operating system and processor. The complete client list remains below.</p>
<div class="chooser-fields">
<label for="client-os">Operating system<select id="client-os"><option value="">Choose a system</option><?php
foreach (['macos'=>'macOS','windows'=>'Windows 10/11','windows-classic'=>'Windows Classic','linux'=>'Linux','amiga'=>'AmigaOS','atari'=>'Atari','riscos'=>'RISC OS','dos'=>'DOS','ios'=>'iOS / iPadOS','android'=>'Android','win16'=>'Windows 3.x','macclassic'=>'Mac OS 8/9'] as $id=>$label) echo '<option value="'.$id.'">'.bitskim_release_escape($label).'</option>';
?></select></label>
<label for="client-cpu">Processor<select id="client-cpu"><option value="">Any processor</option><?php
foreach (['arm64'=>'Apple silicon / arm64','x64'=>'Intel / AMD x86-64','x86'=>'32-bit x86','68000'=>'68000 family','68060'=>'68060','arm2'=>'ARM2','strongarm'=>'StrongARM','8086'=>'8086 or later','powerpc'=>'PowerPC'] as $id=>$label) echo '<option value="'.$id.'">'.bitskim_release_escape($label).'</option>';
?></select></label>
</div><p id="chooser-status" role="status">Choose a system to see matching published downloads.</p>
<div id="chooser-results" class="chooser-results"><?php foreach (bitskim_chooser_choices($catalog) as $choice): ?>
<article data-choice data-os="<?= bitskim_release_escape($choice['os']) ?>" data-cpu="<?= bitskim_release_escape($choice['cpu']) ?>" hidden>
<h4><?= bitskim_release_escape($choice['label']) ?> · <?= bitskim_release_escape($choice['version']) ?></h4>
<p><?= bitskim_release_escape($choice['requirements']) ?></p>
<a href="<?= bitskim_release_escape($choice['url']) ?>">Download</a><?php if ($choice['checksum'] !== null): ?> · <a href="<?= bitskim_release_escape($choice['checksum']) ?>">SHA-256</a><?php endif; ?>
</article><?php endforeach; ?></div>
<p class="chooser-help" hidden>No matching binary is listed in the available release data. Apple silicon builds do not run natively on Intel Macs. Mobile and new ports may be source-only. <a href="#build">See build and platform details</a> or <a href="https://github.com/retrocs-org/bitskim/releases">check published releases</a>.</p>
</div><noscript><p>Choose a download from the complete client list below.</p></noscript>
<?php }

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
