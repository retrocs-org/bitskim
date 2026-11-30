<?php
if (!isset($site)) { http_response_code(404); exit; }
$guideClients = [
 'mac' => ['name'=>'macOS','tls'=>true,'names'=>'UTF-8','mobile'=>false],
 'windows' => ['name'=>'Windows 10/11','tls'=>true,'names'=>'Windows filename rules','mobile'=>false],
 'linux' => ['name'=>'Linux','tls'=>true,'names'=>'UTF-8','mobile'=>false],
 'amiga' => ['name'=>'AmigaOS','tls'=>false,'names'=>'Amiga volume and filename limits','mobile'=>false],
 'dos' => ['name'=>'DOS / mTCP','tls'=>false,'names'=>'ASCII DOS 8.3','mobile'=>false],
 'atari' => ['name'=>'Atari TOS / MiNT','tls'=>false,'names'=>'The selected filesystem; STinG uses ASCII 8.3','mobile'=>false],
 'riscos' => ['name'=>'RISC OS','tls'=>false,'names'=>'RISC OS filename mapping','mobile'=>false],
 'classicwin' => ['name'=>'Windows Classic','tls'=>false,'names'=>'Windows legacy code-page rules','mobile'=>false],
 'ios' => ['name'=>'iPhone / iPad (development)','tls'=>true,'names'=>'Files-provider names','mobile'=>true,'development'=>true],
 'android' => ['name'=>'Android (development)','tls'=>true,'names'=>'Document-provider names','mobile'=>true,'development'=>true],
 'win16' => ['name'=>'Windows 3.1 / 3.11 (development)','tls'=>false,'names'=>'ASCII DOS 8.3','mobile'=>false,'development'=>true],
 'macclassic' => ['name'=>'Mac OS 8/9 (prototype)','tls'=>false,'names'=>'ASCII HFS names, up to 31 bytes','mobile'=>false,'development'=>true],
];
?>
<details class="connection-guide" id="connection-guide">
<summary>Connect two clients · step-by-step guide</summary>
<p>Choose the sending and receiving systems for instructions tailored to that connection.</p>
<div class="connection-guide-controls" data-connection-controls hidden>
<?php foreach (['sender'=>'Sending from','receiver'=>'Receiving on'] as $role=>$label): ?>
<label for="guide-<?= $role ?>"><?= $label ?><select id="guide-<?= $role ?>"><option value="">Choose a client</option><?php foreach($guideClients as $key=>$client): ?><option value="<?= site_escape($key) ?>"><?= site_escape($client['name']) ?></option><?php endforeach; ?></select></label>
<?php endforeach; ?>
</div>
<ol id="connection-steps" aria-live="polite" aria-atomic="true">
<li>Open BitSkim on both devices. Check each platform's requirements in the client list.</li>
<li>Use the same reachable IPv4 network and enable incoming transfers on the receiver. Select its LAN address when more than one interface is shown.</li>
<li>Select the receiver from nearby clients, or enter its IPv4 address and listening port manually.</li>
<li>Choose files, review the destination on the receiver, and approve the transfer. Check the final verification result on both devices.</li>
</ol>
<p><a href="#get">Client downloads and platform requirements</a> · <a href="#build">Manual build instructions</a></p>
<script type="application/json" id="connection-clients"><?= json_encode($guideClients,JSON_HEX_TAG|JSON_HEX_AMP|JSON_HEX_APOS|JSON_HEX_QUOT|JSON_UNESCAPED_UNICODE) ?></script>
</details>
