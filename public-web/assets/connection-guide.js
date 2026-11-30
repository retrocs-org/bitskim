'use strict';
(function () {
  function plan(sender, receiver) {
    if (!sender || !receiver) return ['Choose both systems to see connection-specific instructions.'];
    const steps = [`Open BitSkim on ${sender.name} and ${receiver.name}. Both endpoints need a reachable IPv4 connection.`];
    if (sender.development || receiver.development) steps.push('A selected client is a development build or prototype. Build it from source and review its platform validation limits; this guide does not imply a published binary exists.');
    steps.push('On the receiving device, allow incoming transfers and note its LAN IPv4 address and listening port. Select the interface reachable from the sender, rather than an unrelated VPN or virtual adapter.');
    steps.push('Select the receiving client in the nearby list, or use Connect by IP. The normal desktop port is 46440; use the port actually shown by a mobile build or test guest. Broadcast discovery does not cross routed networks or NAT.');
    if (sender.tls && receiver.tls) steps.push('Use Prefer encryption or Require encryption. For a new encrypted connection, compare the full verification codes on both screens before remembering the device. A displayed computer name is not identity proof.');
    else steps.push('This pair uses plaintext because at least one client has no TLS support. Use a trusted local network. A modern endpoint can use Prefer encryption; Require encryption will reject the plaintext client.');
    if (sender.mobile) steps.push('Keep the mobile app open while choosing a destination. Use Files or the document picker for local files and enabled cloud providers; files may need to download before sending.');
    if (receiver.mobile) steps.push('Keep the receiving mobile app open for the incoming offer. Received items are saved in its Received area and can be exported through the system file picker.');
    steps.push(`Choose the files on the sender and review the receiver's destination and conflict choices before accepting. Destination naming: ${receiver.names}. Individual files are limited to 2 GiB minus one byte; lower target limits still apply.`);
    if (sender.names.includes('HFS') || receiver.names.includes('HFS')) steps.push('The classic Mac prototype transfers one data-fork file at a time. It does not preserve resource forks, Finder metadata or folders; use a suitable encoded archive for classic Mac files that require those features.');
    else steps.push('Use folder transfers only when both clients advertise support. Review any filename mapping or unsupported metadata; file contents alone do not preserve every platform attribute.');
    steps.push('After receiving, check the completion and integrity results. “Written file verified” confirms receiver readback; an unconfirmed receiver result should not be described as verified.');
    return steps;
  }
  if (typeof module !== 'undefined' && module.exports) module.exports = {plan};
  if (typeof document === 'undefined') return;
  const data = document.getElementById('connection-clients');
  if (!data) return;
  const clients = JSON.parse(data.textContent), sender = document.getElementById('guide-sender'), receiver = document.getElementById('guide-receiver'), output = document.getElementById('connection-steps');
  document.querySelector('[data-connection-controls]').hidden = false;
  function refresh() {
    const items = plan(clients[sender.value], clients[receiver.value]);
    output.replaceChildren(...items.map(text => { const item = document.createElement('li'); item.textContent = text; return item; }));
  }
  sender.addEventListener('change', refresh); receiver.addEventListener('change', refresh);
}());
