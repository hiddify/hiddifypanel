# Changelog


## (unreleased)

#### Fix

* Traffic sizes are binary everywhere (1 TB = 1024 GB) 
  _Profile names, the Telegram bot, the Clean IP upload size and the user
form's 1 TB quick pick use 1024. The limit in a profile name keeps its
decimals (10.05GB no longer reads 105GB, 2000 GB reads 1.953TB, not 2TB).
The Clean IP probe accepts 64 KiB and reads at most that much.

From #326 by @Hiddify-Official._

* Cache settings per node and pick clean IPs per operator. 
  _From #331 by @Hiddify-Official, which includes #329.

- Settings caches are keyed by child, so a node's switch no longer reads
  or overwrites the main panel's value, and written keys are cleared
  again when the transaction ends.
- Subscription caches are keyed by the user's operator, so users no
  longer get another operator's clean IP.
- The parent sends the user's operator to nodes, which otherwise picked
  for the parent's address.
- The CDN IP field is read line by line; a range gives one address and a
  field without a usable address falls back to the domain._

#### Other

* Fix(domains): mark and report a dead domain, and stop it slowing updates. 
  _A domain whose name servers are gone held up building the configs for
minutes, and nobody was told about it.

- a name is looked up for 8 s at most, and all the domains at once
- the domains are checked in DNS every 30 minutes; a broken one is marked
  on the Domains page at once, and told in the bell and in Telegram, as is
  its recovery
- public DNS is asked when the server's own DNS fails or stays silent
- the IP4/IP6 part of a config name uses the last known addresses, and
  does not change while a domain gives no answer
- tracebacks in the panel's output no longer show the values of variables

from #354 by @Hiddify-Official_

* Fix(proxy): quote sec-ch-ua-platform like Chrome does. 
  _The header is a structured-header string, so Chrome sends it with the
quotes ("Windows"). The hiddify-core client template sent it bare, unlike
the sec-ch-ua line next to it.

The Xray client template had the same defect and is fixed too, with a
test that renders both templates.

from #45 by @blshkv_

* Fix(admin_v2): open the Telegram bot on t.me when no app takes the link. 
  _The "Telegram Bot" menu item and the connect buttons only opened tg://,
which does nothing without a Telegram app. They now try the app first and
open the t.me page if the panel still has focus. The phone menu closes
after the item is used.

From #71 by @Plus98ir._

* Fix(i18n): correct the Simplified Chinese translation. 
  _Replace wrong machine translations (KCP, SingBox, Export, Status, parent and
child panels, ...), restore HTML tags that had been translated, and give a
text to settings that showed their key name. Language names keep their flags.

from #28 by @k4m7v2pz_

* Fix(i18n): correct the Simplified Chinese translation. 
  _Replace wrong machine translations (KCP, SingBox, Export, Status, parent and
child panels, ...), restore HTML tags that had been translated, and give a
text to settings that showed their key name. Language names keep their flags.

from #28 by @k4m7v2pz_

* Fix(panel): reject outbound geosite entries Xray does not have. 
  _An entry such as geosite:google-cn passed the syntax check, was written into
the Xray routing and stopped Xray from starting. Outbound lists are now checked
against the shipped geosite.dat / geoip.dat on save, and unknown entries already
stored are left out of the generated config with a warning._

* Merge pull request #353 from Hiddify-Official/fix/outbound-config-object. 
  _fix(outbounds): a config sent as an object is no longer a 500_

* Fix(outbounds): a config sent as an object is no longer a 500. 
  _The JSON of a custom outbound may be text or the object; anything unreadable is a 400 with the reason._

* Merge pull request #352 from Hiddify-Official/fix/node-feed-deadlock. 
  _fix(nodes): database locks no longer cut off a node or delay its domains_

* Fix(nodes): the main panel no longer waits 50 s for itself when a node adds a domain. 
  _The sync request kept the node's row locked with the new domain and updated the same row over a second connection: it waited for the lock timeout, and the node gave up three times._

* Fix(nodes): a node keeps its connection after a database deadlock. 
  _A batch of the main panel's changes is written again, and the cores get it even when its answer could not be sent._

* Merge pull request #351 from Hiddify-Official/fix/restore-reset-time. 
  _fix(backup): a restore no longer skips users' traffic resets_

* Fix(backup): a restore no longer skips users' traffic resets. 
  _The day of the last reset was not restored: every user counted as reset today, and a period that ended that day, or between the backup and the restore, was missed._

* Merge pull request #350 from Hiddify-Official/perf/sub-render. 
  _perf(sub): subscriptions and the domain editor are several times faster_

* Perf(sub): subscriptions and the domain editor are several times faster. 
  _The same templates were compiled again for every proxy and domain, and the same values read again from Redis. Compiled code is kept (small texts that come again, with a limit in size), the IP label of a host for 30 s, and whether a proxy is on is read once for the domain editor._

* Merge pull request #349 from Hiddify-Official/fix/restore-keeps-nodes. 
  _fix(backup): a restored panel keeps its nodes and its owner_

* Fix(backup): the owner question, after its review. 
  _- "No": the backup's owner is an agent in the restore itself. It was a super
  admin with its old link until the reinstall was over, or for good when that
  failed. Its own agents stay under it, with its users.
- "Yes" also after an earlier "No": the question comes again, and the agent
  the owner had become is merged into the super admin with its users and
  agents. The API no longer ignores the flag then.
- The two answers say what really happens to the link, the sign-in and
  passkeys.
- The owner's UUID in a backup is checked; the card is cleared after a
  restore; unused glyphs are gone.
- Tests of who is super admin after each answer._

* Feat(backup): the restore asks whether you are the old panel's owner. 
  _Without the switch hidden under Advanced, the owner of the restored panel became an agent and its old admin link and password lost the super admin's power. Both questions of a restore are in one dialog now, each with its two answers and what they do; the restore goes on once they are answered._

* Fix(nodes): nodes stay linked after the main panel is restored. 
  _A backup restored on a new install gives the main panel another panel ID.
Its nodes know it by the old one: they refused its calls (401), their
configs left the subscriptions, and the Nodes page still said "Online".

- Restore asks whether the old panel is off for good whenever the backup's
  nodes know another panel ID (also on the same IP). "Yes" keeps the ID, so
  the nodes stay connected. It replaces the switch hidden under Advanced.
- A restore that could not take the ID, or would cut off nodes this panel
  has now, is refused with the reason, before anything is changed.
- A node that refuses this panel's key shows "Needs linking again".
- A node linked again forgets its earlier parents and ends its open
  connection to them. The old panel could still order it around and detach
  it from the new one.
- Adding a node again when the panel has another address no longer deletes
  the row of the right panel (it said success, then 401).
- What a node applies after "Add Node" runs with the app context (it failed
  with "Working outside of application context")._

* Merge pull request #348 from Hiddify-Official/feat/domain-dns-check. 
  _feat(admin): mark domains gone from DNS or pointing elsewhere_

* Fix(domains): steadier DNS marks, and a dialog that answers in time. 
  _- NXDOMAIN for AAAA no longer drops the A record that was found
- a failure the DNS server reports marks a domain only when a second lookup, a minute
  later, fails too; whether DNS works is asked with a name no cache has
- domains that could not be checked are named, and the page asks for them again, also
  after a failed request and now and then when all is fine
- the IPs dialog also shows the domain's own addresses when its connections go to a
  server domain or clean IP, does not wait for the server's own address, and has one
  time limit for all resolvers
- the check holds no database connection, runs once at a time and ends in 20 s
- a long badge is cut, not laid over the middle column_

* Fix(domains): the middle column starts at the same place in every row. 
  _A row with "Get Certificate" had less free room, so its "Custom Proxies" and
"Show configs of" started 65px before the other rows'._

* Fix(domains): fewer wrong DNS marks, and they go once DNS is fixed. 
  _- a server behind NAT whose IPv4 is not known now, half a DNS answer, and a relay
  reached by its server domain are not marked
- marks are looked up again while there are any and after the IPs dialog closes, and
  belong to the name and mode they were asked for
- one time limit for all domains, no request repeated or sent for a mere reorder
- the IPs dialog uses the same lookup: it timed out for a domain whose name servers are gone_

* Feat(domains): mark domains that are gone from DNS or point to another server. 
  _A domain's DNS was only checked when it was saved. One that expired, or was moved
to another server later, looked fine on the Domains page until its certificate ran out.

The page now asks for it after the list (GET domains-page/dns/): such a row gets a
pale red box and a badge that says why, and opens where the domain points._

* Merge pull request #347 from Hiddify-Official/fix/menu-scrollbar-corners. 
  _fix(admin_v2): keep the menu's scrollbar inside its rounded corners_

* Fix(admin_v2): keep the menu's scrollbar inside its rounded corners. 
  _The menu was both the rounded box and the scroller, and browsers do not cut a
box's own scrollbar at its rounded corners: the ends of the bar stuck out. The
box now only clips, and the menu scrolls in an element inside it._

* Merge pull request #346 from Hiddify-Official/fix/tile-bar-hover. 
  _fix(admin): the hovered bar of a dashboard tile stands out_

* Fix(admin): a tile keeps a strong bar when its period gets shorter. 
  _The hovered bar could be gone in the new period, and no bar was strong then.
The bar's change of colour also respects reduced motion, and the bar under the
pointer is worked out next to where the bars are placed._

* Fix(admin): the hovered bar of a dashboard tile stands out. 
  _Its tip shows a day and its traffic, but nothing told which bar that was. The
hovered bar is the strong one now, and the last bar is again when the pointer
leaves.

The day was also picked as for a line, whose points go from edge to edge: near
the sides of a bar the tip showed its neighbour. A bar has the whole of its
equal share of the width now._

* Merge pull request #345 from Hiddify-Official/feat/telegram-bot-avatar. 
  _feat(admin): show the Telegram bot's own photo on its page_

* Fix(admin): keep the bot's photo through a failed check, and never show another bot's. 
  _- Telegram not answering is a 424 now, not the empty answer of a bot without a
  photo: the page keeps the photo it shows.
- A new token (another bot) clears the photo at once and loads the new one, also
  after Refresh Connection.
- The three requests to Telegram share a limit of 15 seconds.
- Nothing is loaded for a page that was left._

* Feat(admin): show the Telegram bot's own photo on its page. 
  _The page showed the first letter of the bot's name even when the bot has a
profile photo. The panel fetches the photo, since its address on Telegram has
the bot token in it. Without a photo, or without Telegram, the letter stays._

* Merge pull request #344 from Hiddify-Official/fix/openvpn-http-switch. 
  _fix(openvpn): keep it on without HTTP, and allow several devices_

* Fix(openvpn): let a user connect with more than one device. 
  _The server kept one session per user: a second device, or a second profile the app tests, disconnected the first, and the two took turns._

* Fix(openvpn): do not turn OpenVPN off with the HTTP or TCP switch. 
  _Its "http" layer only means "no TLS layer" and the "tcp" of "OpenVPN TCP"
is the network it listens on, as with Mieru: "Allow HTTP Connection" and
the TCP transport switch still turned it off._

* Merge pull request #343 from Hiddify-Official/feat/sstp-ikev2-masque. 
  _feat(vpn): SSTP, IKEv2 and MASQUE servers_

* Fix(vpn): see at once that another program took an IKEv2 port. 
  _The proxies are cached for up to 10 minutes and only a database change cleared
them. A program that took UDP 500/4500 or TCP 4500 in that time was missed by the
next Apply, and hiddify-core did not start._

* Feat(vpn): IKEv2 over TCP 4500, the Hiddify app's fallback where UDP is blocked. 
  _The built-in IKEv2 also listens on TCP 4500 (RFC 9329) and the app's profile gets
tcp_fallback: it tries UDP first. The systems' own clients keep using UDP.

When something else has TCP 4500 (a proxy, a domain's own gateway port, a program
outside the panel) only the fallback is left out: hiddify-core would not start at
all. A domain's own port now counts for UDP 4500 too, where the gateway serves
QUIC._

* Feat(vpn): SSTP Safe on a secret path behind HAProxy, beside SSTP Standard. 
  _SSTP SNI is now SSTP Standard: the fixed path of the standard, on a domain of
its own, for the client Windows has built in.

SSTP Safe is found by its secret path on any direct or relay domain. HAProxy
ends the TLS and the core listens without it, so nothing is encrypted twice.
Only the Hiddify app can use another path, and both the core and the app need
6.3: an older one would refuse its whole config, so neither gets it._

* Docs(vpn): the core fix MASQUE's path waits for. 

* Feat(vpn): SSTP and MASQUE on port 443 only. 
  _Their proxies on ports of their own are gone: a port scan finds those. SSTP needs a domain of its own (SSTP SNI), its switch says how; MASQUE has MASQUE H2 on any direct domain and MASQUE SNI._

* Feat(vpn): warn that SSTP and IKEv2 are easy to identify; a path of its own for MASQUE. 
  _SSTP's path and IKEv2's ports are fixed by the protocols, so one request without a password tells a prober what the server is. The switches say so now. MASQUE's path is the proxy's own instead of the standard one._

* Docs(vpn): MASQUE falls back to HTTP/1.1 where UDP is blocked. 

* Fix(certificates): rebuild the configs with a new certificate, not the cached one. 
  _The domains are cached with their certificate, and a certificate change did not clear them: after an issue or a renewal hiddify-core got the old one again (AnyTLS and every SNI proxy too) until something else cleared the cache and rebuilt it._

* Feat(vpn): MASQUE over HTTP/2 on 443 by its path, on any domain. 
  _MASQUE H2 is on the L7 gateway: HAProxy ends the TLS, finds it by its path and speaks HTTP/1.1 to the core (over HTTP/2 the core refuses the request). It needs no domain of its own; HTTP/3 does (MASQUE SNI)._

* Feat(vpn): SSTP and MASQUE on port 443 behind the SNI gateway. 
  _Two more proxies, SSTP SNI and MASQUE SNI (domains_sni_gateway), for a domain of their own: the gateway sends its TLS and QUIC to them. The ones on their own port stay for servers without such a domain._

* Feat(vpn): IPv6 for the VPN servers, to connect by and inside the tunnel. 
  _- The systems' own clients could not connect by the server's IPv6
  address: they check that the certificate has it, and the shared one is
  of one address. On a server known by its addresses, SSTP, IKEv2 and
  MASQUE use the certificate of all of them now (acme/default_cert.py),
  with an RSA key while IKEv2 is on. IKEv2 answers with the identity the
  client asked for instead of a fixed one.
- The tunnels had IPv4 only, so a user's IPv6 traffic went around the
  VPN. Each has an IPv6 subnet now.
- The cores' configs are rebuilt when that certificate changes._

* Fix(vpn): IKEv2 packets that fit networks below 1500 bytes. 
  _HTTPS pages hung on a path with a smaller MTU (mobile networks, a VPN below): a full tunnel packet plus the ESP and UDP headers did not fit. The tunnel's MTU is 1280 now, as Android's own._

* Fix(vpn): an RSA certificate for IKEv2, for Android's own client. 
  _Android's built-in IKEv2 client takes a server certificate with an RSA key only, and ended with "Unrecognized ASN.1 objects for Signature algorithm". With IKEv2 on, the certificate the IP based proxies share is issued with an RSA key; every other domain keeps its EC key._

* Fix(vpn): accept the proposals Windows offers for IKEv2. 
  _Windows 11 offers only DH group 2 and HMAC-SHA1 for the traffic unless its registry is changed, and ended with "Policy match error". They are the server's last choice._

* Fix(vpn): IKEv2 gives way to a program outside the panel too. 
  _strongSwan or another program on UDP 500 or 4500 kept hiddify-core from
starting. The manager (as root) writes who has the ports before every
config dump; the proxy is then blocked and the Proxies page names the
program. Without that file nothing changes._

* Fix(vpn): IKEv2 gives way to a service on its ports, and review fixes. 
  _- IKEv2's ports are fixed (UDP 500 and 4500). With WireGuard or another
  proxy on one of them, hiddify-core could not bind it and did not start
  at all. The proxy is now blocked then (server, users' configs and
  firewall), and the Proxies page names the port and who has it.
- While IKEv2 is off it no longer reserves those ports: a proxy that
  already used one could not be saved.
- On a core older than 6.2.0, or without a certificate, users no longer
  get configs of servers that do not run.
- The MASQUE client uses the port the server listens on when the admin
  sets different TCP and UDP ports.
- The parts the three server templates share are one snippet._

* Feat(vpn): add SSTP, IKEv2 and MASQUE servers, served by hiddify-core 6.2. 
  _Three proxies on hiddify-core's sstp-server, ikev2-server and
masque-server endpoints, each with its own switch, off by default
(migration _v219):

- SSTP on its own TCP port, for Windows and the Hiddify app.
- IKEv2 on UDP 500 and 4500, the only ports the clients of iOS, macOS,
  Windows and Android know; one port chosen by the admin works too, for
  the app.
- MASQUE on one port, TCP and UDP: HTTP/3, and HTTP/2 where UDP is
  blocked.

Users log in with their uuid. The servers use the certificate the other
IP based proxies share, and are not served without a user, without a
certificate or on a core older than 6.2.0.

Clients: endpoints for the Hiddify app 6.2+ and sing-box 1.15+ only (one
an app does not know breaks its whole config), and an sstp:// link._

* Merge pull request #342 from Hiddify-Official/test/update-stale-tests. 
  _test: update the tests that fell behind the panel, and run them on GitHub_

* Test: update the tests that fell behind the panel, and run them on GitHub. 
  _21 tests failed on dev because the panel changed on purpose and they did
not: agents' quotas and the one Super Admin role, the FinalMask format of
the TLS fragment, SS FakeTLS as a hiddify-core inbound, and migration 200.

The ones about limits and sub-agents now use the real models on a database
in memory, so they check the quota rules themselves. A new workflow runs
all tests on every pull request and on pushes to dev._

* Merge pull request #341 from Hiddify-Official/fix/old-server-ips. 
  _fix(server_ip): show the server's current IPs, not the ones it had before_

* Fix(server_ip): the server's IPs through every change of them. 
  _Several IPv4 and IPv6 addresses, added, replaced and deleted in any order:
- The only live IPv4 is never lost, though an IPv6 is left.
- An IP the server no longer has, but still on the Domains page, comes last and
  is marked in Add a Domain.
- Deleting a relay, CDN, fake or Reality row with the server's IP hides nothing.
- An IP deleted while the look from outside fails (NAT) does not come back, nor
  after a restore. Added again, its row is turned on; one added by hand keeps
  its label.
- The sheet: up to eight addresses of each version in wrapped tabs, and the open
  IP stays open when the fresh answer comes._

* Fix(server_ip): the Domains page decides which of the server's IPs are shown. 
  _An IP deleted on the Domains page was still offered in Add a Domain and on the
IP sheet while the machine had it. It is left out of both now, and comes back
when it is added again. Both read one list: the IPs of the Domains page, the
ones the server has now, and the ones added by hand.

The sheet shows up to four addresses of each version, not two, and its kept
answer in the browser is dropped when a domain changes._

* Fix(server_ip): keep the stored addresses current everywhere, and a good one through an outage. 
  _- The last answer about the outside address is kept while the local
  addresses are the same: a failed lookup does not hide a good one. Behind
  NAT it is asked again every few minutes.
- The scheduler syncs the stored addresses every 5 minutes. An
  auto-detected one is hidden at once and removed after an hour missing,
  unless the admin labelled it or turned it off.
- Config templates and the routing allowlist skip the old addresses too.
- get_ip (quick setup, Telegram, admin links) follows an IP change at once.
- The This Server sheet keeps room for an address added by hand.
- An address an admin edits counts as added by hand, and one written
  differently (upper-case IPv6) is not stored twice._

* Fix(server_ip): do not show the IPs the server had before. 
  _After a server's IP was changed, Add a Domain still offered the old ones for
the DNS record, and the This Server sheet showed them instead of the current
one: the auto-detected addresses were stored once and never removed, and the
sheet listed them before the live ones and kept two of each version.

Both now show the addresses the server has now, then the ones added by hand.
sync_server_ips also removes the auto-detected addresses that are gone. When
the public address cannot be looked up (behind NAT), nothing is dropped._

* Chore: update hiddifypanel/user_front. 

* Merge branch 'dev' of github.com/hiddify/Hiddify-Panel. 

* Merge pull request #325 from Hiddify-Official/feat/torrent-block-layers. 
  _feat(torrent): Block BitTorrent that blocks only torrent, off by default_

* Fix(torrent): _v192 reads the setting from the database, not the cache. 
  _A "missing" cached by another process before _v1's rows were saved would
let _v192 turn a new install's "off" on; read the row itself. The _v193
docstring no longer claims _v191 / _v192 are reserved._

* Fix(torrent): new installs start off from _v1, not from a fresh-node guess. 
  _Telling a new install apart inside _v192 (migrations starting at version 0)
misjudged servers whose db_version sits under another node and installs
interrupted mid-migration, and kept module-level state. _v1 runs only on a
new install: it now creates Block BitTorrent off, and _v192 stays "on when
missing" for servers updated from a panel older than the setting (their Xray
always blocked BitTorrent). Servers that have the row keep their value. The
restore override is dropped: it could turn the setting on for nodes whose
settings did not come from the backup._

* Fix(torrent): off only for new installs; updates and old backups keep blocking. 
  _Off by default must not turn blocking off on servers that had it: before
_v192 existed, Xray always blocked BitTorrent.
- _v192 gives the setting off only to a node whose migrations start from
  version 0 (a new install), on to a server updated from an older panel; a
  server that already has the setting keeps its value.
- Restoring a backup from before the setting: _restore_v192 turns it on (the
  new install's own "off" is not the backup's choice); the restore's data
  fixes prefer a _restore_v<N> over _v<N>.
- Drop a dead commented-out torrent_block default in _v1._

* Feat(torrent): Block BitTorrent is off by default. 
  _New installs (and new child nodes) start with Block BitTorrent off; the
admin turns it on when the server's datacenter forbids torrent. _v192 only
creates the setting when it is missing, so servers that already have it
keep their value: no admin's setting changes on update._

* Fix(torrent): match a WireGuard HTTP announce by its request line. 
  _The announce rule needs the request to start with "GET /announce" (u32)
and "info_hash=" in its first 1000 bytes: a web page with info_hash= in its
URL and "/announcements" in a header is no longer cut, and no packet is
searched without a cap. The warning says that only some rules may be
missing; with the setting off the IPv6 chain is removed even when IPv6 is
off now._

* Fix(torrent): compare WireGuard signatures with u32, constant cost per packet. 
  _xt_string's --to only filters where a match may lie: the search still scans
the packet's whole head, so without a length cap every download packet was
searched. Each signature is now compared at its fixed place (the start of
the TCP / UDP or uTP payload) with u32, a few word compares whose cost does
not grow with the packet; a text search runs only on a packet whose first
bytes already match (DHT ids, HTTP GET announces). IPv4 follows the header's
own length, IPv6 assumes the fixed 40-byte header.

Tested over WireGuard: sites, DNS, a WireGuard handshake, a Minecraft ping,
random UDP and handshake bytes mid-stream pass; the TCP and uTP handshakes,
DHT query and BEP 42 reply, UDP tracker connect and HTTP announce are
dropped._

* Fix(torrent): search each WireGuard signature only where it sits. 
  _Each BitTorrent signature is searched in a short byte window at the start
of the TCP / UDP (or uTP) payload, sized for IPv4 and IPv6 headers, instead
of the first 256 bytes of every packet up to 1000 bytes:
- the same bytes in the middle of a download never match,
- a handshake merged with the next data by GRO (a packet over 1000 bytes)
  is still found,
- each packet costs a shorter search._

* Fix(torrent): block only BitTorrent, no extra CPU. 
  _- hiddify-core: the bittorrent rule matches TCP only, as in xray. The uTP
  sniffer looks at two bytes, so a WireGuard handshake (a VPN inside the
  proxy) and a Minecraft Bedrock ping were rejected as BitTorrent.
- WireGuard firewall rules: search only packets up to 1000 bytes (-m length)
  instead of a connection's first packets (connbytes), which forced conntrack
  accounting on for every connection of the server; full-size download and
  upload packets only get the length check. The DHT rules no longer search
  every UDP packet.
- WireGuard HTTP announce: needs both "/announce" and "info_hash=", so a web
  page with info_hash= in its URL is not cut.

Tested through xray, hiddify-core and WireGuard: sites, DNS, a WireGuard
handshake, a Minecraft ping and random UDP pass; BitTorrent handshake,
trackers and DHT are blocked._

* Fix(torrent): review fixes for the BitTorrent block layers. 
  _- xray: the bittorrent rule goes after the DNS rule and matches TCP only;
  xray's uTP sniffer is loose enough to take a DNS or game packet for uTP.
  Trackers and DHT stay blocked by host name.
- firewall: with Block BitTorrent off, the mangle chain and its FORWARD
  jumps are removed, not left empty; a warning is printed when the kernel
  lacks xt_string / xt_connbytes; DHT replies are matched with BEP 42's
  "ip" key first too, announces with info_hash anywhere in the query.
- torrent_block.py: one shared instance, the xray DNS hosts map rendered
  with tojson._

* Feat(torrent): block trackers, DHT and WireGuard torrent with Block BitTorrent. 
  _Settings > General: Block BitTorrent now stops a torrent client from
finding peers, not only its plain handshake, so the server never joins a
swarm (the usual reason a datacenter blocks a server):

- xray: the bittorrent rule moves before the users' preferred outbounds
  and the outbound manager's rules, which used to route torrent around it.
- xray and hiddify-core: public tracker and DHT bootstrap hosts are
  blocked in routing and answered NXDOMAIN in DNS (proxy_v3/torrent_block.py:
  exact host names, whole domains only where they exist for a tracker).
- WireGuard (kernel NAT, never seen by the cores): the firewall drops only
  packets with a BitTorrent signature (handshake, DHT, UDP tracker magic,
  HTTP announce) in a mangle chain that is emptied on every run, so turning
  the setting off removes it. Handshake/tracker checks look at a
  connection's first 10 packets only.

Nothing else is blocked: normal sites, DNS and UDP pass as before._

* Merge pull request #327 from Hiddify-Official/fix/admin-form-bottom-gap. 
  _fix(admins): the admin form scrolls past its buttons, as the user form_

* Fix(admins): the admin form scrolls past its buttons, as the user form. 
  _The button bar sat on the sheet's bottom edge, so nothing showed under the
buttons. As the user form: the scroll area keeps 1.25rem of room at the end
and the sticky bar stops above it (bottom: -1px), so the form scrolls past
the buttons and shows under them. The earlier sheet max-height change is
reverted: the user form has none._

* Revert "fix(admins): the admin sheet always keeps clear of the home indicator" 
  _This reverts commit 4b65399e0d1df0d6ce0ba9d434b7238ee874d8ca._

* Fix(admins): the admin sheet always keeps clear of the home indicator. 
  _With no home-indicator room in its button bar, the sheet itself keeps clear of
the screen's edges: PrimeVue's 90% height, but never closer than the safe area
plus 0.75rem (a short screen, a phone turned sideways)._

* Fix(admins): no empty band under the admin form's buttons in the iPhone app. 
  _The admin form's button bar added the home indicator's room
(env(safe-area-inset-bottom)) under the buttons. The sheet floats in the
middle of the screen, already clear of the home indicator, so in the
installed iPhone app that room was an empty band under the buttons, hiding
the page behind it. The bar now ends right under the buttons._

* Feat(warp): WARP per node, and a node can follow the parent's WARP again. 
  _A node's WARP was always a copy of the parent's: accepting Cloudflare's
terms on the node answered 403 and saving warp_mode there had no effect.

A node still follows the parent's WARP until its super admin saves WARP
in the node's Settings. From then on (new hidden setting warp_node_own,
migration _v218) an import of the parent's outbounds keeps the node's
WARP. "Follow the parent's WARP" in Settings hands it back: it takes
only the parent's outbounds, at once, and says why when it cannot.

The parent's sync now only grants the WARP terms to a node and no longer
takes back an acceptance given on the node.

From #333 by @Hiddify-Official._

* Feat(warp): WARP per node, and a node can follow the parent's WARP again. 
  _A node's WARP was always a copy of the parent's: accepting Cloudflare's
terms on the node answered 403 and saving warp_mode there had no effect.

A node still follows the parent's WARP until its super admin saves WARP
in the node's Settings. From then on (new hidden setting warp_node_own,
migration _v218) an import of the parent's outbounds keeps the node's
WARP. "Follow the parent's WARP" in Settings hands it back: it takes
only the parent's outbounds, at once, and says why when it cannot.

The parent's sync now only grants the WARP terms to a node and no longer
takes back an acceptance given on the node.

From #333 by @Hiddify-Official._

* Merge pull request #334 from Hiddify-Official/fix/node-ipv6-parent-host. 
  _fix(node): IPv6 addresses of a panel in node URLs and panel links_

* Fix(node): IPv6 addresses of a panel in node URLs and panel links. 
  _A panel's domain list can hold an IPv6 address (an IP certificate makes it a
usable host). The node built https://2001:db8::1/<path>/ for it, and requests
fails on that with LocationParseError: a node's full sync with its parent
raised as soon as that address was tried. A panel link on an IPv6 host
(https://[2001:db8::1]/<path>/<uuid>/) was also refused as invalid when a node
was registered or the parent's link was set.

- endpoints.url_host(): an IPv6 address in brackets and in one short form
  (also with a port); an IPv4 address without brackets; a name as it is
- endpoints.host_key() / _address_key(): one form of a host to compare (no
  brackets, lower case; the port when it is not 443); they never raise
- base_url(), ordered_bases(), alternates(), _node_at(), the parent's own URL
  for a new node and a child's domain check use them
- extract_parent_info_from_url() reads https://[IPv6]/... and refuses brackets
  around something that is no IPv6 address
- tests/test_node_ipv6_hosts.py_

* Merge pull request #335 from Hiddify-Official/fix/search-mark-font. 
  _fix(admin_v2): search highlights keep the text's font_

* Refactor(admin_v2): one shared MarkText for the users and admins search. 
  _The users and admins lists each had their own copy of the search
highlight component and its style. Move it to
shared/components/MarkText.vue so both stay the same._

* Fix(admin_v2): search highlights keep the text's font. 
  _The Sakai global mark rule set font-family: monospace, so the matched
part of a name in the users and admins search (and any mark in the
HTML editor preview) switched from Vazirmatn to monospace. Drop it at
the source; every highlight already sets its own padding and colour._

* Merge pull request #337 from Hiddify-Official/fix/tricks-center. 
  _fix(admin_v2): centre the Tricks cards and the preset/Docs pill labels_

* Fix(admin_v2): centre the Tricks cards and the preset/Docs pill labels. 
  _In the domain dialog's Tricks panel (CDN / Worker domains):

- The template cards (None / TLS Fragment / Custom) aligned icon, text
  and check to the top. The cards of a row stretch to the tallest, so
  when one hint wraps to more lines the others kept their text at the
  top, and the icon sat 7.5px (the check 9.7px) above the middle. They
  are centred now (align-items: center).
- The Latin labels of the fragment preset chips and of the FinalMask
  Docs pill sat about 2.3px above the middle. 'Lato' heads the font stack
  but is never loaded, so Latin is drawn by Vazirmatn (or the system font
  in Liquid Glass on Apple), whose line box keeps more room above the
  capitals. The labels are now block spans with
  `text-box: trim-both cap alphabetic`, which centres the capitals for
  whichever font draws them; the padding keeps the old pill heights.
  Only for Latin/Cyrillic UI languages (other scripts have no capitals
  to centre on) and inside @supports; Persian and other browsers keep
  the old layout._

* Merge pull request #336 from Hiddify-Official/fix/dialog-actions-glass. 
  _fix(admin_v2): dialog button bar fits the dialog in every theme_

* Fix(admin_v2): the free test card's labels are cut only sideways. 

* Fix(admin_v2): centre the labels of every button, not only the bottom bars' 
  _The same text-box rule now covers all PrimeVue buttons and toggles: they
share the font, so their labels sat as high as the bars' did._

* Fix(admin_v2): centre the text beside the buttons in the save and send bars too. 

* Fix(admin_v2): bar label shift for Cyrillic, Korean, Bengali and Amharic takes effect. 
  _A shift under a pixel was rounded away by the browser._

* Fix(admin_v2): centre the bottom bars' button labels, a faint line around the floating bars. 
  _- The labels in the bottom bars sat up to 3.7px high, depending on the
  script: Vazirmatn's line box has more room above the letters. text-box
  trims a label to its capitals and the padding gives the line height back
  evenly (same button size); scripts without capitals get a measured shift.
- The floating bars of the glass themes get a very faint outline: their
  edge was lost on a light surface and in Smart Caddy (no shadow).
- A bar right under a dialog's text or box keeps some distance from it._

* Fix(admin_v2): the other bottom bars: Cancel fill, admin form, quick setup on phones. 
  _An audit of every bottom bar in admin_v2 (35 dialog bars, the admin form,
the settings/protocols save bar, the broadcast send bar, quick setup):

- Four Cancel buttons had no severity (SSH 'Trust this server?',
  AddDomainDialog, BundleExportDialog, TemplateCreateDialog): primary text
  with no fill. They are secondary now, like every other Cancel.
- The light fill of secondary text buttons also applies in the admin
  form's own bar and in quick setup's bar.
- Quick setup on phones: the Back / Next bar is meant to be fixed at the
  bottom of the screen, but '.qs > *:not(.qs__bg)' (position: relative)
  is more specific than '.qs-nav', so it stayed in the page flow under the
  card as a square white box. The phone rule is '.qs > .qs-nav' now._

* Fix(admin_v2): dialog button bar (Cancel / Save) fits the dialog in every theme. 
  _The sticky button row of a form dialog (.dialog-actions, ~25 dialogs, and
the user form's own copy .uf-actions) stopped at the dialog content's
padding: the form scrolled beside and under it, the bar had square corners
inside a rounded dialog, in Liquid Glass it was see-through without blur,
the buttons touched the edge of the user form's rounded bar, and Cancel
(grey text, no fill) was hard to see.

- Solid theme (Hiddify): in a dialog the bar spans the dialog edge to edge
  down to its bottom (the content's bottom padding moves into the bar),
  with a top hairline and bottom corners that follow the dialog's.
- Glass themes (Smart Caddy, Liquid Glass): the bar floats like the user
  form's (the themes' bar material), with 0.5rem of room on every side and
  rounded corners.
- Secondary text buttons in the bar (Cancel, Back, Refresh) get a light
  fill, also while disabled, and a pressed state; two Cancel buttons
  without severity now match.
- An empty bar is hidden; a dialog without content padding
  (LegacyActionDialog) sets --dialog-content-pad so the bar measures from
  its real edge.
- The user form uses .dialog-actions instead of its own copy._

* Merge pull request #338 from Hiddify-Official/fix/user-form-narrow-phone. 
  _fix(admin_v2): the user form no longer scrolls sideways on narrow phones_

* Fix(admin_v2): the user form no longer scrolls sideways on narrow phones. 
  _Below 640px the form's grid used a plain 1fr column, which is never
narrower than its content: the name + tag row made the form 11px wider
than a 320px screen. It is minmax(0, 1fr) now, as on wider screens._

* Merge pull request #339 from Hiddify-Official/fix/latin-text-centred. 
  _fix(admin_v2): Latin text sits in the middle of buttons, chips, tabs and rows_

* Fix(admin_v2): Latin text sits in the middle of buttons, chips, tabs and rows. 
  _Vazirmatn draws the panel's Latin text (Lato heads the font stack but is
never loaded), and its line box has far more room above the letters than
below: in 137 of 145 kinds of small controls the label sat 1.3 to 2.9px
above the middle. The languages not written in Arabic script now use
'Vazirmatn UI': the same font file with 0.13em moved from the descent to
the ascent. Glyphs and line heights are unchanged. Arabic, Urdu and Pashto
keep the original, Persian its own font.

Names that may be Persian and are cut with an ellipsis are cut sideways
only, so the tails of their letters stay whole._

* Merge pull request #340 from lymanjre/fix/user-page-links. 
  _fix(user): answer the DoH and SSH config addresses of the user page_

* Fix(user): answer the DoH and SSH config addresses of the user page. 
  _- /<client path>/dns/dns-query, shown on the user page, was served by nginx until v12 and ended in a 404 since:
  HAProxy sends it to Cloudflare, without the headers that tell who asked
- /singbox-ssh/ and /singbox.json ended in a 500 (KeyError on the SSH host keys), and their old template was no
  longer valid JSON: they give the full sing-box config, which has the SSH proxies_

* Chore: update hiddifypanel/user_front. 

* Chore: update hiddifypanel/user_front. 

* Fix(custom-proxy): a new proxy gets the templates of its protocol, transport and TLS. 
  _From #332 by @Hiddify-Official.

A new Trojan, WireGuard or WebSocket proxy was saved with the form's fixed
VLESS + TCP + TLS link and a server inbound without a protocol: it showed up
as "VLESS TCP TLS" and the server did not serve it. A new proxy now starts
from the built-in proxy with the same combination (POST
/custom-proxies/starter/), and validation warns about a server template
without an inbounds/endpoints block.

In IP and SNI gateway modes, which have no TLS field, the built-in's own TLS
is taken. REALITY Termination, which has no client configs, is not a starter,
and a late starter answer no longer undoes a later server core pick._

* Fix(admin_v2): same gap above and below the phone menu in every browser. 
  _The phone menu was 100lvh tall (the screen without the browser's bars), so
in Chrome on Android its bottom gap and round corners ran off the screen.
Size it from the visible screen (dvh) with one gap above and below, keeping
clear of the home indicator, navigation bar and Telegram's insets. The
desktop menu uses dvh too. Old browsers keep the vh height.

From #324 by @Hiddify-Official._

* Fix(admin_v2): phone-safe traffic and number fields in Users. 
  _Android keyboards send no keypress, so PrimeVue's InputNumber lost digits
in Chrome on phones. The user form, bulk create and "add limits" dialogs
now use TrafficInput and NumberStepper, and the Telegram id is a plain
numeric text field. An empty limit or package length is no longer saved as
0, unlimited shows as "Unlimited", and a late details request no longer
fills another user's form.

A typed or stepped-to 0 GB stays 0, a stray key typed inside a Telegram id
no longer cuts it, and the add form no longer stays on the loading
skeleton after closing a slow edit.

From #328 by @Hiddify-Official._

* Fix(i18n): admin panel texts missing in 26 languages. 
  _Translate the admin_v2 texts that had no translation, and move the
hardcoded English texts (IP info, install guide, Telegram prompt, SSH and
share-link errors) and the missing QR camera buttons into keys. Translate
the install guide for bn, ur and my too, and let the Telegram preview's
buttons wrap longer labels.

From #330 by @Hiddify-Official._

* Fix(settings): saving a Telegram bot token no longer fails with "10" 
  _vue-i18n reads a bare "@" as a linked message, so the "bot connected"
toast threw right after the settings were saved. Escape it in all
languages and add a test for it.

When the bot does not connect, Settings now says why and how to fix it,
with a "Try again" button: the panel reports the result for a token that
was sent again, not only for a changed one. The bot token is also removed
from the connection error before it is shown or logged.

From #149 by @Hiddify-Official._

* Fix(settings): cache settings per node so a saved switch no longer flips back. 
  _hconfig(), get_hconfigs() and get_hconfigs_json() resolved the current
child inside the cached function, so the panel and its nodes shared one
cache entry. The child is now resolved before the cache is used, and the
client config builder keys its cache by child too.

Protocol switches are compared with the database on save, the page
reports a switch that was not saved and marks one whose proxies are all
off. Written settings are cleared again when the transaction ends, and
releasing a SAVEPOINT no longer clears or drops the pending cache clear.

From #329 by @Hiddify-Official._

* Merge pull request #323 from Hiddify-Official/fix/ip-default-cert. 
  _fix(acme): panel opened by an IP gets a certificate for that IP_

* Fix(acme): a browser opening the panel by an IP gets a certificate for that IP. 
  _HAProxy loaded data/cert as a folder and sent its first file (alphabetical) to a
client without SNI, so a server with an IPv4 and an IPv6 address sent the IPv6
certificate to a browser opening https://<IPv4> ("not private"), while the
Domains page said Valid.

- acme/default_cert.py keeps data/cert/_default/default.crt: one Let's Encrypt
  certificate for every IP address of this server that has a valid certificate
  of its own (one that can not be validated never blocks the others); issued
  again when the set changes or it is due; until then the certificate of one
  address (IPv4 first), or a self-signed one for all of them; a real default is
  never swapped for a self-signed one early
- HAProxy binds get `default-crt <file>` BEFORE `crt <data/cert>` (a crt
  declared first stays a default), also on admins' template overrides; only on a
  server with an IP address among its domains (name-only servers are unchanged)
- issue_ips: one order for several addresses; selfsigned.make_many
- the scheduled renewal, --force and a domain's own certificate job refresh it;
  the export at apply keeps it right without the network; renewals reach the
  running HAProxy without a reload
- Domains page: an IP whose certificate is valid but not the one sent without SNI
  shows "Valid · not used for the IP" and a notice (28 languages)_

* Merge pull request #322 from Hiddify-Official/feat/proxies-ios. 
  _feat(admin_v2): iOS-style Proxies list with the editor in a sheet_

* Fix(admin_v2): proxies list rows that scroll sideways fade at the edge with more behind. 
  _On a narrow phone the state segments and the filter pills ran past the card and a
pill was cut by its edge; the edge with more now fades, like iOS._

* Fix(admin_v2): proxies review fixes (typing in a sheet's multi-select, list pinning, fold timers, quiet reload) 
  _- typing in a multi-select's filter or footer field in a sheet no longer sends the
  focus back to the sheet
- the list pins against the open select, not the first expanded element
- the focus patch is shared by all sheets, with a count
- one fold timer per client config card
- the quiet reload after a first save fills the form like a full load
- old first/sort/dir hash keys are read once and dropped
- unused proxy.sectionInbound removed_

* Fix(admin_v2): the editor sheet does not jump when a select opens or closes on an iPhone. 
  _Safari scrolled the page behind the sheet to show a select's focused hidden input
(overflow: hidden does not stop it). While the sheet is open, focus from code
does not scroll and a scroll of the page behind is undone, except while the user
types in a field (the keyboard may need it)._

* Fix(admin_v2): a select's list in an editor sheet lands against its field on an iPhone too. 
  _Measure where a fixed box lands at the screen's corner and offset the list by it
(Safari placed it well above the field), and place it again when it grows._

* Fix(admin_v2): a select's list in an editor sheet opens against its field (fixed to the screen) 
  _PrimeVue places the list at the field plus the page's scroll; with the page
locked behind the sheet, Safari on an iPhone reported that scroll off and the
list opened far from its field the first time._

* Fix(admin_v2): snippet / fragment template titles read as words (Snippet: Stream Sockopt, Base fragment: DNS) 

* Fix(admin_v2): known words in multi-word template titles by name too (Telegram FakeTLS, SNI Gateway) 

* Fix(admin_v2): one-word and Security: template titles spelled by name too (Httpupgrade -> HTTPUpgrade, Vless -> VLess, tls_http -> TLS + HTTP) 

* Fix(admin_v2): catalog template titles with their values spelled by name (Protocol: Trojan, Stream: xHTTP) 

* Style(admin_v2): core selects in the proxy editor show each core's colour dot. 

* Fix(admin_v2): client cores by their names in the proxy editor (SubLink, XRay, SingBox, Hiddify Core, Clash) 

* Fix(admin_v2): a field's label, control and hint each keep their own place (the Common Proxy switch sat on its label) 

* Fix(admin_v2): a client config card folds first and is closed after, so the fold is not held back. 

* Fix(admin_v2): client config cards fold by their measured height (the 0fr grid trick jumped) 

* Fix(admin_v2): a client config's card folds smoothly when it closes, too. 

* Feat(admin_v2): redesign the proxy editor in the iOS Settings style. 
  _- a hero card: the mode's tile in the protocol's colour, the name, slug,
  protocol / transport / TLS chips and a big green on / off switch; the
  built-in and parent-setting notes as soft banners
- General / Server / Client as an iOS segmented control with a sliding thumb;
  a tab change slides in from its side (mirrored in RTL)
- the fields in inset grouped sections (Identity, Connection, Routing and
  Ports, Server, Inbound Template, Client Configs) with icons and notes; the
  label beside the field on a wide card, above it on a phone
- a built-in's "Override" is a small switch beside the label (orange when the
  admin's own value is used) instead of a checkbox in the input; the TLS
  override can now be used (it sat in a locked block)
- client cores as pills, each config a card that opens and closes smoothly
- the menus that open from an editor sheet take its glass in the glass themes

Same fields, ids and logic as before._

* Style(admin_v2): the proxy editor's categories in their own colours, as the list shows them. 

* Style(admin_v2): light glass for the proxy editor's tabs and cards in the glass themes' sheet. 

* Fix(admin_v2): review fixes for the Proxies list and its editor sheet. 
  _- a prefetched proxy is forgotten when the list switches, enables or deletes
  it (the sheet showed, and Save sent back, the old state); prefetch on mouse
  press only (a touch that starts a scroll fetched every row it passed)
- one shared prefetch cache (shared/utils/detail-cache.ts) for the Templates
  and Proxies lists
- the editor forgets the code editor focused for "insert template" whenever it
  reloads; after a first save it refreshes in place (no placeholder, editors
  kept)
- unsaved changes: on at the first change, the exact comparison a moment after
  typing stops (the form holds whole config templates); a field or a lazy tab
  that normalizes its value when shown is not a change
- an old link with both on / off and "changed" keeps "changed" (the state
  control shows one)
- each row's search text is built once per load; transport and TLS names come
  from the editor's translations_

* Perf(admin_v2): the proxy editor builds a tab's code editors when it is first shown. 
  _Six hidden Monaco editors (server and client tabs) were built every time the
editor opened. The tabs are lazy now; the editor that was focused for
"insert template" is forgotten when its tab goes away._

* Perf(admin_v2): the proxy sheet asks for the lists and the proxy together, prefetched. 
  _The editor took the meta, then the proxy, one after the other. Now both at
once: the meta comes from the cache the list just filled (shared with the
Templates pages), the proxy from a prefetch started when its row is pressed._

* Feat(admin_v2): redesign the Proxies list in the iOS style, editor in a sheet. 
  _- a frosted sticky bar: one search, an iOS segmented control for the state
  (All / On / Off / Changed, with counts), and filter pills (protocol,
  transport, mode, core, TLS, domain modes, tags) that open iOS pull-down
  menus with checks and live counts
- proxies in inset cards, one section per mode (L7 / SNI / DNS gateway, IP,
  no inbound), each row: a tile with the mode's vector glyph in its protocol's
  colour, the name, transport · TLS (↑/↓ when they differ) · core, the protocol
  and domain-mode tags, common / changed / built-in badges, an iOS switch,
  round Duplicate / Delete buttons and a chevron (also on phones)
- Generate All Configs and Reset All to Defaults in the header's "more" menu
- a row (or New Proxy) opens the proxy in the shared editor sheet
  (?edit=<id>); the editor page still works and is the same component
  (embedded: no page header, no route changes, unsaved changes tracked and
  asked about before Duplicate / Import, Save busy from the first moment,
  a notice with Try Again when the proxy cannot be loaded)
- old filter links (#proto=, #mode=, #on=, #qf=, #dm=…) still open_

* Merge pull request #320 from Hiddify-Official/fix/dns-proxy-templates. 
  _fix(dns_proxy): MasterDNS config no longer fails to render_

* Fix(dns_proxy): MasterDNS config no longer fails to render. 
  _server_config.toml.j2 called include_path() without ctx, so rendering raised
"missing 1 required positional argument: 'slug'" and no MasterDNS tunnel
started. The manager already writes encrypt_key.txt next to server_config.toml
(trimmed to the key length DATA_ENCRYPTION_METHOD needs) and starts the server
in that folder, so point ENCRYPTION_KEY_FILE at it._

* Merge pull request #321 from Hiddify-Official/fix/dns-tunnel-client-configs. 
  _fix(dns_proxy): subscriptions include the DNSTT and MasterDNS tunnels_

* Fix(dns_proxy): subscriptions include the DNSTT and MasterDNS tunnels. 
  _The DNS-gateway presets had no client core, so a user's subscription never
had a config for the DNS tunnels the admin turned on: the tunnels ran on the
server but no app could use them.

- hiddify-core/client/presets/dnstt.j2: a hidden dnstt outbound for the
  domain (panel public key and DNSTT resolvers), with a SOCKS outbound inside
  it that logs in to socks_for_proxies as the user, where dnstt-server
  forwards.
- hiddify-core/client/presets/masterdns.j2: a masterdns outbound (SOCKS5 mode,
  XOR, the panel key cut to 32 characters as encrypt_key.txt on the server;
  smart_pool so the resolvers may include "auto").
- One config per domain, not one per ip4/ip6 address: the tunnel does not use
  the server's IP.
- Slipstream gets no client: hiddify-core has no Slipstream outbound._

* Merge pull request #307 from Hiddify-Official/feat/drag-feedback. 
  _feat(admin): smooth drag reorder with sound and haptic feedback_

* Merge branch 'dev' into feat/drag-feedback. 

* Merge pull request #312 from Hiddify-Official/feat/admin-traffic-unit. 
  _feat(admins): smart GB/TB traffic field and iOS-style admin form_

* Merge branch 'dev' into feat/admin-traffic-unit. 

* Merge pull request #315 from Hiddify-Official/feat/template-variables-ios. 
  _feat(admin_v2): redesign Template Variables, fill and mask values_

* Revert "fix(admin_v2): Template Variables list holds still while the pager bar is dragged" 
  _Back to the previous behaviour (the list holds its tallest height while
the bar is dragged, then shrinks smoothly): the lock cut off rows of a
taller page during the drag.

This reverts commit 5588d2dee._

* Fix(admin_v2): Template Variables list holds still while the pager bar is dragged. 
  _The list keeps the height it had when the handle was grabbed (a taller
page is cut off, a shorter one leaves room), so nothing moves under the
finger and the pager has nothing to scroll back; on release it opens or
closes smoothly to the new page's own height, leaving no empty space.
A toolbar resize during a drag keeps the lock; drag listeners are
removed on unmount; only the primary pointer starts a drag._

* Fix(admin_v2): steady pager while dragging on Template Variables. 
  _The list keeps its tallest height while paging (a short page no longer
pulls the pager and the bar's handle up) and the page numbers get a
fixed slot, so the page field beside them stays put._

* Perf(admin_v2): Template Variables turns pages without the fade. 
  _Dragging the pager bar turns many pages a second; the section fade
restarted on every page and the list trailed behind the handle. The
fade stays for search and group changes._

* Style(admin_v2): Template Variables pager without Previous / Next. 
  _The bar, « », the page numbers and the page field already move between
pages; the page field now sits right after the page numbers._

* Style(admin_v2): compact pager on Template Variables. 
  _Two rows on a wide card (count, bar, Previous / Next; page numbers
with the rows-per-page beside them), no inner rule, smaller controls;
fits a 320 px phone._

* Fix(template-variables): second review round. 
  _- Secrets are found by name parts that also catch new settings (key,
  token, api, auth, decryption, cloudflare, ...); public keys stay
  visible. The Cloudflare API token and vless_decryption were shown.
- Dotted sample paths (domain.cert.*) are read through nested dicts and
  masked by every part of the path.
- The catalog keeps the load state: a late failure of an older reload
  no longer shows an error over a loaded list, values stay on screen
  until the new ones arrive, a failed load (or a new language) loads
  again on the next open of the Insert Variable dialog.
- Row keys are group + access path + repeat counter, stable when the
  panel adds other variables.
- The title of a cut cell is a button with aria-expanded (keyboard and
  screen readers); one ResizeObserver serves every cell._

* Fix(template-variables): review fixes for the redesigned page. 
  _- Mask every secret value: proxy paths, encryption keys, PSKs, UUIDs,
  license, unique id, WARP+ code, Redis URL, ACME accounts and cert key
  lines (only the last 4 characters of one-line text show).
- Users List shows every field of the sample user (each masked and cut
  on its own); the `users` roots of Template Context get no value.
- Rows get a unique key (group + index): two rows share `users`, which
  gave duplicate Vue keys and merged values into the wrong row.
- The page and the editor's Insert Variable dialog share one catalog
  loader: names first, values merged by row key, stale answers of an
  earlier reload dropped, failures shown with a Retry button.
- A cell opens when its text is actually cut (measured, also on
  resize), by tap, Enter or Space; selecting text inside it does not
  toggle it.
- Group names and hints fall back to English in other languages.
- Panel settings read through the cached get_hconfigs_json.
- Removed the unused chevron glyph, values cache and translation keys._

* Feat(admin_v2): page Template Variables 10 cells at a time with the shared pager. 
  _The endless list made the page very long; the Users page's pager (bar,
page numbers, Previous / Next, rows per page 10/25/50) now sits under
the list in its own card._

* Feat(admin_v2): redesign Template Variables as an iOS-style grouped list. 
  _- Frosted sticky bar with a rounded search field and group pills (with
  live counts) instead of the table filters.
- Variables grouped in inset cards with vector group tiles; each cell
  shows the label, the access path, the current value and the
  description, and copies the ready-to-paste snippet with one tap.
- Long values and descriptions are clamped and open on tap; rows are
  drawn in steps so phones stay smooth.
- Group names, hints and new strings translated (en, fa).

fix(template-variables): fill the panel settings' current values

The values request never set hconfig.* (205 rows always showed "—").
Values are now filled, and secrets (keys, tokens, passwords) of
settings, the sample user and domain show only their last 4 characters._

* Merge pull request #317 from Hiddify-Official/feat/base-configs-ios. 
  _feat(admin_v2): redesign the Base Configs list in the iOS style_

* Fix(admin_v2): second review round for the base config sheet and form. 
  _- Import: the server hands the base config back unsaved (it adds the file's
  templates only), so the file fills the form and shows "Not Saved"; a file for
  another side / core is refused on a saved config (import it from New Base
  Config); unsaved edits are asked about first
- Duplicate asks about unsaved edits in the form itself (the page asks too)
- errors use the panel's apiErrorMessage; a failed check clears the old result
- the side is translated in one place (side-label.ts), the form's Side field
  included; the title badge waits for the record to load_

* Merge branch 'feat/templates-ios' into feat/base-configs-ios. 

* Fix(admin_v2): second review round for the template sheet. 
  _- the "Discard changes?" question is one shared composable (useDiscardConfirm);
  the template form asks it before Duplicate itself, so the /templates/<id>
  page asks too
- the built-in notice and the title chips wait for the template to load (no
  old or default values over the load-failed notice)
- template categories are translated in one place (category-label.ts), the
  form's Category field included_

* Fix(admin_v2): review fixes for the base config sheet and form. 
  _- Save is busy from the first moment (the check included): a double Save or
  Ctrl+S makes one record; a failed save or check says so (with the server's
  reason)
- a base config that cannot be loaded shows a notice with Try Again
- an import that saved another base config opens that one in the sheet, so a
  Save never writes the imported fields onto the config that was open
- Duplicate in the sheet asks first when there are unsaved changes
- the side chip in the sheet's title is translated like the list's
- the list uses the shared useEditorSheetRoute; its phone styles in one block
- the preview dialog takes the shared es-glass class (glass themes only)_

* Merge branch 'feat/templates-ios' into feat/base-configs-ios. 

* Fix(admin_v2): review fixes for the template sheet and its shared parts. 
  _- the sheet's URL / Back / unsaved-changes logic moves to
  shared/composables/useEditorSheetRoute.ts (the Base Configs list uses it too)
- Duplicate in the sheet asks first when there are unsaved changes (the copy
  is made of the saved template)
- a template that cannot be loaded shows a notice with Try Again instead of a
  placeholder that never ends (shared/components/EditorLoadFailed.vue)
- one frosted-glass class for the phone sheet and the dialogs over it
  (es-glass in _utils.scss, glass themes only)
- the rows' phone styles in one media block_

* Feat(admin_v2): base config rows show a chevron on phones too, at the row's end. 

* Merge branch 'feat/templates-ios' into feat/base-configs-ios. 

* Feat(admin_v2): template rows show a chevron on phones too, at the row's end. 

* Merge branch 'feat/templates-ios' into feat/base-configs-ios. 

* Style(admin_v2): the Insert Variable dialog is frosted glass in the glass themes. 

* Style(admin_v2): the template preview dialog is frosted glass in the glass themes. 

* Fix(admin_v2): the base config's on switch is green, also when a built-in locks it. 

* Feat(admin_v2): open a base config in a sheet over the Base Configs list. 
  _The list opens a base config (or a new one) in the shared EditorSheet
(?edit=<id> in the URL), like the Templates list: Esc / Ctrl+S, Back closes it,
unsaved changes are asked about, the list reloads after a change. The form moves
to BaseConfigEditorForm, shared with the /base-configs/<id> page; it loads its
lists and the record together, shows a placeholder while loading and tracks
unsaved changes. Phones keep Import / Export behind a "more" menu._

* Merge branch 'feat/templates-ios' into feat/base-configs-ios. 

* Refactor(admin_v2): the template sheet's shell becomes a shared EditorSheet. 
  _The window/sheet, its keys, Back handling, page lock and phone glass move to
shared/components/EditorSheet.vue (slots for the bar and the body), so other
lists can open their editors the same way. The shared texts move to
editorSheet.* in en/fa._

* Style(admin_v2): template sheet a little more glassy on phones. 

* Fix(proxy_v3): deleting a template resets the list sync throttle. 

* Fix(admin_v2): template sheet review fixes and light glass on phones. 
  _- Back (browser, Android, Safari edge swipe) asks before dropping unsaved changes
- Back with a dialog over the sheet closes the dialog first
- rows prefetch on press, touch or focus only; expired prefetches are dropped
- phones: solid sheet in the default theme, light frosted glass in Smart Caddy and Liquid Glass_

* Fix(admin_v2): review fixes for the shared touch changes. 
  _- useMenuSwipe: an edge tap's replayed click goes to the element touched
  (bubbling MouseEvent): an icon's own @click.stop runs again (the close
  x of an SSH tab near the edge selected the tab instead), and it works
  on an SVG. Only the template sheet (data-own-edges) blocks the edge
  swipe, not every aria-modal (PrimeVue Popover / DatePicker set it).
- fitEditorToContent: a finger's pointer events still reach the page
  (sent again from the document: a "close on tap outside" listener
  hears them), the touch's mouse events are cancelled so Monaco never
  starts a selection from them, and a finger that only stops the page
  gliding does not focus the editor._

* Fix(admin_v2): the template sheet is solid on phones under the glass theme. 
  _Without the backdrop blur (removed on phones for smooth scrolling), the
glass theme's see-through content colour let the list show plainly
through the sheet and its title bar. On phones both now paint the
theme's solid base colour (--lg-base, defined for every theme and mode)._

* Fix(admin_v2): the template sheet's text view is as tall as the editor it becomes. 
  _The plain-text view shown until Monaco is built had a fixed height
(13 px font, cut at one screen); when Monaco replaced it, a long
template grew from about 650 px to 11,600 px at once and a scroll in
progress jumped or stopped. It is now set like the editor: Monaco's
font and 19 px lines, its 52 px gutter, wrapped lines, the toolbar's
room above and the same minimum height._

* Perf(admin_v2): code editors grown to their text scroll smoothly on phones. 
  _- disableLayerHinting on the two fitted Monaco editors: no GPU layer as
  tall as the whole text (a 323-line template made an 11,600 px layer,
  at 3x pixels on a phone, and the page stuttered over it).
- fitEditorToContent also keeps a finger's pointer events from Monaco:
  a drag only scrolls the page (no hidden-textarea focus, no selection
  started under it); a real tap places the cursor and focuses the
  editor. A mouse or a pen is unchanged._

* Fix(admin_v2): the template sheet scrolls from the screen's edges on phones. 
  _- useMenuSwipe cancelled every touch that started within 28 px of
  either screen edge (to keep iOS' back swipe away), so a drag started
  there on the open sheet did not scroll it at all. A touch that starts
  on an element with data-own-edges (the sheet) is left to it.
- Phones: no backdrop blur on the sheet or its title bar (the sheet
  covers the screen; the blur only cost frames while scrolling).
- The editor's height comes from container units (.tes-body is a size
  container), not a ResizeObserver writing a CSS variable on every
  resize.
- The list's Monaco warm-up skips while a sheet is open._

* Fix(admin_v2): no menu swipe over the template sheet; quiet Monaco's own cancels. 
  _- A swipe that starts on an open modal (aria-modal) or the sheet's
  backdrop is left to it: the menu no longer opens behind the sheet.
- Monaco rejects its own pending work with "Canceled" when an editor
  goes away mid-start (a sheet closed right after opening); those
  rejections stay out of the console, every other one is untouched._

* Fix(admin_v2): closing the template sheet on a phone app opened the menu. 
  _The installed app on a phone keeps a back guard (back opens the menu);
the sheet's Close stepped back, hit the guard and opened the menu, so a
second tap was needed. Now:
- useBackOpensMenu lets an open sheet take back first (onBackStep): back
  closes the sheet (asking about unsaved changes) instead of opening the
  menu; with nothing registered it behaves as before.
- In the app the sheet closes by replacing the URL, not stepping back.
- useMenuSwipe: an open modal ([aria-modal]) stops the edge swipe from
  opening the menu behind it, and a tap on an edge replayed as a click
  clicks the button around an icon (an SVG has no click()).
- The menu's edge tab hides while the sheet is open._

* Fix(admin_v2): the template sheet's keys work after it loads another template. 
  _After a first save or a duplicate the sheet loads the new template and
the focused field goes away; the keys (Esc, Ctrl/Cmd+S, Tab) were only
heard inside the sheet, so Esc stopped closing it. They are heard on
the document while the sheet is open, the focus goes back into the
sheet, and an Esc the code editor used is left alone._

* Perf(admin_v2): the template sheet shows its content at once. 
  _- The editor and side panel are built once the template is loaded (for
  its own core), with a shimmer placeholder before: no requests for the
  default core any more.
- The cores / categories and the template load together; the list
  shares its cores / categories with the sheet (kept 5 minutes, Reload
  asks again), and a row asks for its template as soon as it is pointed
  at or touched, so the sheet usually finds it ready.
- The Templates list fetches the Monaco editor while idle, so the first
  template opened does not wait a second for it._

* Perf(templates): sync the built-in catalog at most once a minute on list requests. 
  _GET /proxy-templates/ ran sync_templates (re-reading the whole catalog
from disk) on every call, about a second each; the Templates page, the
editor's side panel and its include menu all ask for it. The catalog
only changes with an install or update, which sync it themselves, so a
list request now syncs once a minute per child and worker._

* Feat(admin_v2): open a template in a sheet over the Templates list. 
  _- A row, New Template and Duplicate open the template in a sheet instead
  of a new page: a large window on a desktop, a sheet from the bottom on
  a phone, both with a spring-in, over a blurred list that keeps its
  place. An iOS-like title bar: Close, the title with core / category
  chips and the built-in badge, Duplicate and Save.
- The open template is in the URL (?edit=<id> / new): a refresh opens it
  again, Back closes it. Esc closes, Ctrl/Cmd+S saves, focus stays
  inside, unsaved changes are confirmed before closing; the list reloads
  after a save.
- The editor (details card, the content editor, the templates to
  include) is one component, TemplateEditorForm, shared by the sheet and
  the /templates/:id page, which gets the same look; a duplicate or a
  first save asks its host to show the new template._

* Feat(admin_v2): redesign the Templates list in the iOS style. 
  _- Frosted sticky bar: one search over description, slug and core
  (instead of two column popovers; old #desc= / #slug= links open as
  #q=), a segmented control for the category with a sliding thumb, and
  coloured core pills, each with live counts.
- Templates as rows of an inset card: a core-coloured tile with a
  vector glyph of the category, the title, the slug, core / category
  tags, the built-in badge, a chevron to the editor and round
  duplicate / delete buttons (duplicate waits for its request; a failed
  load shows a Retry notice).
- Compact pager (scoped styles, the shared component is unchanged):
  two rows on a wide card, no Previous / Next, the page field after
  the page numbers.
- Paging without jumps (the last page holds 2 rows, the others 10):
  while the bar is dragged the list holds its tallest height; a taller
  page opens over 0.3 s while the window scrolls by the pager's drift
  each frame, so the handle stays under the finger and every row shows;
  a page shorter than the window gets temporary room under it; at rest
  the held height and the room close smoothly. Honours reduce motion.
- Category names translated (en, fa), English fallback otherwise._

* Fix(admin_v2): Base Configs review fixes. 
  _- meta (which seeds the built-ins) loads before the list again; one load
  at a time, an older answer is dropped; Reload waits while loading.
- The switch keeps the keyboard focus while saving (aria-disabled, the
  click is ignored) and writes the saved state to the row shown now.
- Delete waits for its request and reports a failure.
- A side or state from a hand-made link that does not exist means no
  filter; the segmented control always keeps one option in the Tab
  order.
- Segmented controls are radio groups, core pills toggle buttons
  (aria-pressed); clearing the search keeps the focus in the field.
- The editor's built-in hint says built-ins are always on._

* Feat(admin_v2): core filter on the Base Configs list. 
  _Coloured core pills (like the Templates page) under the side and state
controls, with live counts that respect the other filters; #core= links
choose the pill again._

* Fix(admin_v2): segmented thumb follows each option's width (late web fonts) 

* Fix(base-config): saving a custom base config failed with HTTP 500. 
  _PATCH /proxy-base-configs/<id>/ on a non-built-in row passed child_id
twice to ProxyBaseConfig.add_or_update (the row's dict has it too):
'got multiple values for keyword argument child_id'. Switching a custom
base config on / off and saving it in the editor both failed._

* Feat(admin_v2): redesign the Base Configs list in the iOS style. 
  _- Frosted sticky bar: one search over name, description, core and
  version (instead of four column popovers; old #name= / #desc= /
  #ver= / #core= / #on= links still open), and two segmented controls,
  side (All / Server / Client) and state (All / On / Off), with live
  counts.
- The configs grouped in two inset cards, Server and Client, like the
  iOS Settings sections; each row: a core-coloured tile with a vector
  glyph of its side, the name, the description, core and version tags,
  the built-in badge, an iOS switch, round duplicate / delete buttons
  and a chevron to the editor. A switched-off config is greyed.
- The switch reverts and says so when saving fails; duplicate waits for
  its request; a failed load shows a Retry notice.
- No pager: 15 configs in two groups show at once.
- Side names and hints translated (en, fa), English fallback otherwise._

* Merge pull request #318 from Hiddify-Official/fix/pager-rtl. 
  _fix(admin_v2): page bar runs right to left in RTL languages_

* Fix(admin_v2): page bar runs right to left in RTL languages. 
  _The pager bar was forced left to right in every language, so in Persian
page 1 sat on the left. It now follows the reading direction: page 1 at
the start (right in Persian), the fill, the page bubble and « » mirror.
Used by the Users list and every list with the shared pager._

* Merge pull request #319 from Hiddify-Official/fix/safari-floating-menu. 
  _fix(admin_v2): the phone menu keeps Safari's bottom bar as glass_

* Fix(admin_v2): no empty room under the phone menu's last item in the installed app. 
  _The installed app has no Safari bar, but iOS still reports a gap between 100lvh
and 100svh there: the menu kept that much empty room under its last item._

* Fix(admin_v2): Liquid Glass blurs the page behind the phone menu again, like iOS. 
  _The page is locked while the menu is open, so the page-tall mask's blur is
drawn once, not on every scroll frame._

* Fix(admin_v2): the phone menu keeps Safari's bottom bar as glass. 
  _On iOS 26 Safari, opening the phone menu turned Safari's glass bottom bar into
a solid grey band: Safari paints the bar in the colour of a fixed layer at the
screen's edge (the menu's dark mask), and draws fixed layers only down to its
bar.

- the dark mask is part of the page (absolute, as tall as the page), so the
  page under the glass bar is dimmed too and Safari has nothing to sample
- the phone menu is a floating panel (0.6rem from the edges, round corners,
  the full screen's height), also part of the page: placed at the scroll
  position when it opens (AppLayout keeps --menu-scroll-y), clipped at the
  page's end so it never makes the page longer; its last items keep clear of
  Safari's bar and the home indicator
- the page behind is locked while the menu is open
- the menu tab sits at the floating menu's edge; a drag moves the menu one to
  one with the finger
- Liquid Glass: the menu's mask keeps the dialogs' tone, without the blur (a
  page-tall blur would cost frames)

Desktop is unchanged._

* Merge pull request #314 from lymanjre/fix/dns-tls-mode-new-domains. 
  _Fix/dns tls mode new domains_

* Fix(config): turning DNSTT on needs a reinstall. 
  _install.sh installs services/dns_proxy (the dns_proxy user, dnstm and the
tunnel binaries) only when dnstt_enable is on, but the setting only applied
the configs, so a panel where it was off at install never got them and the
router failed with "Unknown user dns_proxy". Same as wireguard_enable._

* Fix(dns_proxy): pass the server template's params to the tunnel files. 
  _include_path rendered the args / config template with ctx only, so every
DNS tunnel failed with "'params' is undefined". include_path now takes extra
variables, and the DNSTT, Slipstream and MasterDNS server templates pass
their params._

* Fix(domains): offer DNS tunnels in a DNS domain's custom proxies. 
  _DNS gateway proxies (DNSTT, Slipstream, MasterDNS) were left out of the
domains page proxy list, so no domain could pick one and no DNS tunnel ever
ran. List them as a "DNS Tunnel" group: a domain in TLS mode DNS sees only
that group, picks one tunnel (a DNS tunnel runs only on the domains that
picked it, so there is no Automatic for it), and other domains never see it._

* Fix(domains): let a new direct domain use TLS mode DNS for DNS tunnels. 
  _The DNS card was only shown for domains that already had it, so on a fresh
install no domain could be put in the direct-dns bucket and the DNSTT,
Slipstream and MasterDNS custom proxies were never offered in the domain's
custom proxy picker. Offer DNS for direct domains in the add wizard and the
domain dialog, fall back to valid when the mode changes away from direct,
and don't build a panel link for a DNS tunnel domain._

* Merge pull request #313 from Hiddify-Official/fix/ip-pin-no-coords. 
  _fix(dashboard): IP map pin without coordinates: size, country map_

* Feat(dashboard): the IP map shows the country when there are no coordinates. 
  _Some addresses (often IPv6) come with a country but no coordinates: the pin
did nothing when tapped, which looked broken. It now opens the map framed on
that country (highlighted, no dot), with a note that only the country is
known; Open in Maps searches the place. A small country is shown no closer
than 350 km across, a country across the date line is framed whole._

* Fix(dashboard): the IP sheet's pin keeps its size without coordinates. 
  _With no coordinates (an IPv6 without a location) the pin is a bare svg.
The rule that sizes the svg inside the pin button also matched it
(svg.ipmap-pin outweighs .ipmap-pin) and set it to 100%: the pin filled the
whole line (233 px instead of 15)._

* Merge pull request #311 from Hiddify-Official/fix/admin-labels-sub-agent. 
  _fix(admins): sub-agents, not sub-admins; labels in Title Case_

* Fix(admins): sub-agents, not sub-admins, and admin labels in Title Case. 
  _An agent can only create agents under it: the labels say sub-agent (the Adds
Sub-Agents chip, the Add Sub-Agents permission, filters, counts, hints).
Labels, titles and buttons of the admin pages are in Title Case._

* Merge pull request #310 from Hiddify-Official/fix/tags-save-order. 
  _fix(tags): quick tag clicks are saved in order_

* Fix(tags): quick tag clicks are saved in order and shown right. 
  _Each click sent the account's whole tag list, and overlapping saves came back
(and could be stored) out of order: a tag showed on when it was off, or the
reverse. Per account one save is on the way at a time; clicks meanwhile change
what is wanted, and the latest list is sent once the save is back, until the
server has it. Only the last answer is shown; a failure shows what the server
last confirmed (it wiped the other changes). A live refresh, or the list
reloaded, keeps the tags being saved; the result reaches the page even when a
filter hid the row. Bulk tag clicks during a save wait their turn (they were
dropped). Changing only a default tag's color no longer renames it to the
translated word. The counts come from the server after each save._

* Merge pull request #309 from Hiddify-Official/fix/tag-dot-no-check. 
  _style(tags): no tick inside a chosen tag's colour dot_

* Style(tags): a chosen tag's dot is filled, with no tick in it. 

* Merge pull request #308 from Hiddify-Official/fix/outbounds-toggle-busy. 
  _fix(outbounds): one switch change no longer blocks all for seconds_

* Fix(outbounds): flipping one switch no longer greys out all of them for seconds. 
  _The list answer (and so every change) rebuilt the whole routing just to read the
region: every user and domain, and sometimes two IP look-ups on the internet of
2 s each. It now reads the country setting only. On the page one shared busy
flag disabled every switch while a change ran: now only the row being changed
waits; changes go one after another (in order, nothing overlapping on the
server). A refused, failed or cancelled change reads the list again and the
switches show the server's state (a switch kept its own flipped value); a newer
change keeps its highlight its full time.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
(cherry picked from commit 51bc7bf451d4fee73e39302de2737061a217911e)_

* Merge pull request #306 from Hiddify-Official/fix/outbounds-rtl-handle. 
  _fix(outbounds): rows follow the page direction in RTL_

* Fix(outbounds): the default row's arrow mirrored in RTL. 

* Fix(outbounds): rows follow the page direction, handle on the right in RTL. 
  _The outbound rows were forced left-to-right, so in Persian and other RTL
languages the drag handle, number and accent sat on the left. The row now takes
the page's direction: handle, number and accent on the right, the switch and
actions on the left. All sides were already logical and the drag is vertical._

* Merge pull request #305 from Hiddify-Official/fix/dashboard-stray-quote. 
  _fix(admin): dashboard breaks in Safari (stray quote in a template)_

* Fix(admin): dashboard renders in Safari (a stray quote in the node chart) 
  _Two average-label bindings in NodeHealthCard ended with an extra quote, which
the template compiler turned into an attribute named '"'. Safari rejects that
name (InvalidCharacterError), so every render of the card threw: the dashboard
half-drew, dialogs froze and leaving the page failed._

* Merge pull request #304 from Hiddify-Official/fix/pwa-framed-page-safe-top. 
  _fix(admin): framed pages start below the topbar in the installed app_

* Fix(admin): framed pages start below the topbar in the installed app. 
  _In the installed app (PWA) the topbar is taller by the status bar (--safe-top);
framed pages (API docs, classic pages) only left 4rem for it on phones, so their
top was hidden under the bar. They now leave the topbar's real height._

* Merge pull request #303 from Hiddify-Official/fix/scanner-isp-org-name. 
  _fix(clean-ip): show the company name of an unlisted ISP_

* Fix(clean-ip): an operator Hiddify has no name for shows its company name. 
  _The Scanner's network card read "An ISP Hiddify has no name for" for any
network not in Hiddify's list (a VPN abroad, a small operator). It now shows the
company the AS belongs to; the VPN notice below already tells it is another
country._

* Merge pull request #302 from Hiddify-Official/feat/admin-quota-given. 
  _feat(admins): own use apart from what each agent gave its sub-agents_

* Fix(admins): second review fixes for the quota meters. 
  _- an agent above the viewer is not named in a shared quota, nor its limit and
  use (only what is left, as before)
- a user count limit of 0 reads 0, not no limit (nothing can be added)
- what the super admin sets on an agent right under it is that agent's limit,
  not a gift; unlimited traffic given further down counts in its given row
- the sharers of a quota are worked out once, at most 50 listed
- one ResizeObserver for all fitting bars; the text over the fill is cut the
  same way as the text under it
- My Account shows its own use and what it gave apart, as the admins list does
- a click without pointerType (older Safari) follows the press before it_

* Feat(admins): each agent's own use apart from what it gave its sub-agents. 
  _The admins list shows, for an agent with sub-agents, its own use on top and a
dashed row of what it gave them out of its own quota (with arrows), the super
admin included (its own users on top; below, its agents' limits and its gifts
further down). Gifts from the super admin show on the agent that got them,
an agent without a limit of its own shows whose quota it shares, and Online is
a count only. Each meter, badge and given amount opens an Apple-style card
(hover after a rest, a tap on phones, Enter), with who got how much and the
whole list in a sheet. Meter text fits its bar in every language and the
columns line up row to row. "Sub-admins" read "Sub-Agents" in these labels._

* Fix(admins): the super admin's no-floor rule in the floor itself. 
  _No floor for the super admin is now set where the floor is computed
(least), not in one :min of the template, so every limit field and its
buttons get it, also fields added later (the traffic field's own input)._

* Fix(admins): the super admin's − button goes below what is in use too. 
  _The super admin may set a quota below its use; typing it was allowed,
but the − button stopped at the use. The button now goes down to 0 for
the super admin._

* Fix(admins): an agent's usage reset frees its quota; the super admin gives without limits. 
  _Resetting an agent's usage from the Admins page did not seem to work: since
the traffic quota counts what an agent gives out (its users' data limits plus
spent traffic), and a reset only cleared the spent part, the number did not
move. The super admin was also held by the agents' quotas, and what it gave
an agent came out of the quota of the agent above it.

Agent reset (by an admin above it):
- Its traffic counter starts from 0 and its whole traffic quota is free
  again; its users are not changed. The parent's quota pays for it, up to
  its own share (AdminUser.reset_charge); its sub-agents that spend its quota
  are freed too.
- What its users' limits were is marked on each user (User.quota_free_traffic,
  bookkeeping only), so taking some back later (a delete, a lower limit, a
  reset) frees nothing twice (User.free_after_limit, User.reset_cost).

The super admin has no limits and takes from nobody's quota:
- Its raise of an agent's quota is its gift (AdminUser.gift_*), not charged
  to the parent; its lowering takes the gift back first. It may set a quota
  below the agent's use, and make an agent unlimited under a limited parent
  (gift_unlimited_traffic: the parent keeps paying its share as before,
  unlimited_share_traffic; beyond it the agent's use counts nowhere).
- What it gives an agent's users (a new user, a move, more data, turning one
  on, a reset or renew) is marked on the user (User.quota_free_user /
  quota_free_active / quota_free_traffic), set once per flush from each
  user's final state; deleting or lowering takes the mark back.
- Admins above an unlimited gift may not give out more under it (it would
  count for nobody): AdminUser.gift_outsider.
- Restores, node syncs, a deleted agent's users moving up and the periodic
  resets mark nothing; the marks and gifts travel in backups and syncs.

Paths: the Admins page, the v1/v2 admin and user APIs, bulk actions and the
Telegram bot. One migration (_v217) adds the columns._

* Merge pull request #301 from Hiddify-Official/feat/toast-time-ring. 
  _feat(toast): a ring around the close button shows the time left_

* Fix(toast): review of the PR. 
  _- the close button is no longer autofocused (a toast must not take the
  focus away; Safari showed the first one's autofocus as a focus ring),
  so the keyboard focus gets a clear ring in the toast's colour again and
  the .kbd-nav mode in main.ts is gone
- one AppToast component holds the Toast's pass-through and close icon
  slot for AppLayout and QuickSetupView_

* Feat(toast): a ring around the close button shows the time left. 
  _A toast that closes by itself shows a ring on its close button's rim,
filling from 12 o'clock clockwise in the toast's colour; it is full when
the toast goes. Its length is the toast's own life, set per message
through the Toast's pass-through (toast-pt.ts); the ring is an SVG
stroke in the close icon slot (ToastCloseRing).

Two things learnt on the way: PrimeVue's ripple puts an inline
overflow: hidden on the close button (a ring drawn outside it is cut
off), and Safari counts the first autofocus of the close button after a
page load as a keyboard focus, so the focus style now shows only while
the keyboard is in use (.kbd-nav)._

* Merge pull request #300 from Hiddify-Official/feat/backup-ios-list. 
  _feat(backup): iOS-style Backup page, Nodes option and restore fixes_

* Fix(backup): each restore option brings back only its own part. 
  _Settings, Users and Domains could each change parts of the others:

- One table (hiddify.RESTORE_PARTS) says which option brings back each
  section of a backup, and set_db_from_json follows it:
  Settings: settings, outbounds, proxies, proxy templates, custom
  proxies, server IPs (only from this same server). Users: users,
  admins, tags. Domains: domains, certificates. A test keeps every
  backup section owned by exactly one option.
- Outbounds (routing, WARP, Block) came back with Domains alone; proxy
  templates, custom proxies and server IPs with either; the tag list
  with Settings alone.
- The nodes' rows came back with Users alone (empty nodes that made the
  panel a parent); this panel's own row only with Settings now.
- The data fixes for old backups changed this panel's settings when only
  domains were restored: each runs only with the parts it changes.
- A user's extra params from the backup put back the other panel's id
  of the preferred outbound (upsert had set this panel's).
- The backup's outbound order is kept; an outbound only this panel has
  can no longer become the default by sharing a position.
- The nodes' domains are linked again to their built-in proxies after
  those are made (after the commit).
- first_setup is cleared after the restore (a restored setting set it
  back); the summary's domain count leaves out the other server's own
  names, as the restore does; an owner GUID chosen for another backup
  is cleared with the source; keeping the panel ID needs Settings or
  Domains; the option hints say what each brings back.
- The accounts' local columns are written with one query per 500
  accounts, not one each._

* Fix(backup): moving a panel and its nodes to new servers. 
  _A backup restored on new servers (every IP changed) brought the old
nodes back as live ones, and the panel waited for them everywhere:

- A node that cannot be connected to is marked down for a minute,
  shared by every worker (Redis); connecting gives up after 5 s. The
  dashboard, the requests to sync after a user change and the users'
  subscriptions skip a down node instead of waiting 30 s for each one,
  each time. Subscriptions ask the nodes at once, not one by one.
- The nodes' problems check no longer holds every admin page behind its
  lock.
- Restored nodes have not called this panel: they are "waiting", not
  online with the old panel's times.
- A FakeTLS domain's CDN IP that is the old server's becomes this
  server's.
- A new node is given a direct domain only when its DNS points at this
  server (a domain still pointing at the old one sent the node there),
  and a registration that left no node row here is an error
  ("registered_elsewhere"), not a success with a same-named old node.
- Restore option "Keep the panel ID of the backup" (off by default,
  only for a backup with nodes): this panel takes the old panel's id,
  so the old nodes keep working with it. Turning it on explains what on
  and off do; the Restore card says when a backup is from another
  server and its nodes come back waiting.
- The nodes' built-in proxies are restored after the restore's commit
  (making their catalog commits), so a failed restore still changes
  nothing.
- The summary no longer shows the admins as restored without Users._

* Fix(backup): restoring a backup on another server. 
  _A backup restored on a new install of another server lost data and left
the old server's traces behind:

- The restore committed part by part: a failure half-way left a half
  restored panel. It now commits once at the end (the caller rolls back).
- Admins and users were saved with the node-sync model, which leaves out
  the columns that stay on a panel: sign-in username, password hash and
  alias, the admins' customization, free package and spent traffic, the
  users' extra configs and IP limit. The backup carries them now.
- The other server's own domains (its IP and <IP>.sslip.io) came back
  and gave users configs to the old server.
- The new install's "default" user (3000 GB, 10 years) stayed working.
- An admin listed before its parent was put under the owner; the
  hierarchy fix moved the backup's second admin under the owner; the
  final pass moved the sub-admins of an orphan instead of the orphan.
- Child.upsert matched by the local id first and overwrote another
  node's row.
- Only two data migrations ran on old backups, and always: the ones
  newer than the backup's db_version run now (VLESS key, telemt, fake
  domains, Reality).
- Settings are restored before the outbounds, which a changed WARP /
  domestic setting used to rewrite.
- config_tester_disabled names proxies by slug in the backup (ids differ).
- An unreadable proxy template is skipped instead of failing the restore.
- Restoring only settings or domains no longer adds the admins.
- No admin uuids in the log._

* Fix(backup): second review of the Nodes option. 
  _- a node's own backup: its parent row (and its rows) stay when the nodes
  are left out; only the nodes go (backup_node_ids)
- the backup's own panel is the child with id 0 (older backups may list
  a node first), and it is put first before the restore
- a restored node's built-ins: its catalog is synced first, so the
  backup's changes to them are applied, not dropped
- this panel's counts on the page match the file's (its own custom
  proxies; nodes without a node's parent row)
- nodes: null means not sent (restored)
- a failed restore is stashed again from the untouched compressed bytes
  (no deep copy of a large backup)
- one query for the panels' ids in a backup's built-ins; the client no
  longer overrides the option (the server ignores it without nodes)
- Russian: the option is named like the count (Узлы)_

* Fix(backup): review of the Nodes option. 
  _- Nodes is not a part on its own (a node alone would come back empty);
  its hint says it brings the nodes' share of the parts you restore
- the option starts on for each backup, and a backup without nodes always
  sends it on: an earlier choice never drops a main panel's rows unseen
- without_nodes runs only when the backup has nodes; a backup without
  childs (an older one) is all the main panel's
- one helper says which rows are the main panel's (backup_row_is_main)
  and which childs are nodes (backup_nodes: not a node's parent row); the
  summary counts the main panel's settings and custom proxies too
- built-in proxies in a backup say their panel (child_unique_id): a
  node's change no longer lands on the main panel
- a backup lists its childs by id (the main panel first)
- the restore runs on a copy: a retry gets the stashed backup unchanged
- tests for the cases above_

* Feat(backup): choose whether the nodes are restored. 
  _Restore gets a Nodes option (shown when the backup has nodes, on by
default). Off: only the main panel is restored. The backup keeps only
the first of its childs, and in every section whose rows belong to a
panel (child_unique_id) only the main panel's rows: a node's row left in
would bring the node back half made (get_child creates a bare node).
Older clients that do not send the option keep restoring the nodes.
The nodes' count turns gray when they will not be restored._

* Fix(backup): review of the PR. 
  _- a wheel begun after the press (a mouse wheel, a new swipe) takes the
  page back at once; only the momentum already running is held
- the Apply page's glide keeps its 20 ms-a-frame clock (maxStepMs), so
  the frame that builds the run panel does not make it leap; a press
  while its automatic glide runs takes it over, so the press holds
  the momentum
- the wheel stream is judged lazily, only when a glide needs it
- the domains' "…" shows only when the summary left some out
  (domain_names_more); a stale comment removed_

* Feat(backup): iOS-style Backup page with live glyphs and soft scroll. 
  _- Make a Backup and Restore stand equally tall; Save on the Server /
  on Telegram get a faint purple / blue wash
- the backups on the server: an iOS inset grouped list like the Apply
  page's logs (tiles, tinted action circles, a ⋯ menu on phones), the
  last six shown so both columns are full
- Restore card: counts in the page's colours (one CountTile and colour
  map), the parts as an iOS group with coloured tiles and green switches,
  a part that will not be restored turns gray, every domain in a row that
  scrolls sideways with arrows (the summary now sends all of them)
- every glyph on the page is a live vector glyph (BackupGlyph): only its
  inside moves on hover or tap, and it comes to rest at the end of its
  cycle; the log tile's arrow no longer blinks
- Restore glides softly to the Restore card (shared glideToTop, also the
  Apply page's run panel): its own clock, trackpad momentum held, the card
  takes the backup once the page is there; a download holds the page on
  Mac Safari (scroll-hold)
- Apply Now in Apple's system blue; one shared iOS context menu style;
  PageHeader gets an icon slot_

* Merge pull request #299 from Hiddify-Official/fix/apply-update-card-last. 
  _fix(apply): action cards were stretched beside the tall Update card on desktop_

* Fix(apply): action cards no longer stretched beside the tall Update card. 
  _Since the Update card has its version box and the Update / Check buttons it is
about twice as tall as the other cards. On desktop it sat in the first row,
so Apply Changes and Reinstall were stretched to its height and left half
empty (and Restart / Check Status on narrower screens).

Now Update takes the last column beside both rows, and the cards of a row are
as tall as each other (buttons in line):
- 4 columns: Apply (2), Reinstall | Restart, Check Status (2) | Update
- 3 columns: Apply, Reinstall | Restart, Check Status | Update
- 2 columns and phones: Update last, across the row
The columns follow the width the cards have (a container query, in rem so a
larger font gets fewer columns; without container queries the cards fill as
many columns as fit). Update is last in the page too (keyboard and screen
reader order), its last run stays right above its buttons, and the loading
placeholders sit in the cards' places._

* Merge pull request #297 from Hiddify-Official/fix/telegram-icons-settings. 
  _fix(tgbot): duplicate icon options in Settings, slow saves, token in logs_

* Fix(tgbot): the bot token stays out of the log of a failed Telegram request. 
  _A request's error carries its URL, and the URL the token: the icon sets'
and the Telegram Bot page's log lines now write it as bot<token>._

* Fix(tgbot): a blocked Telegram is not waited on at every icon save; one load at a time. 
  _- Saving the icon settings lifts only the refusal mark; the one-minute
  "Telegram could not be asked" mark is lifted only by a new token, so a
  blocked Telegram is not waited on again at every save.
- Nothing after the commit can turn a saved icon setting into an error
  (redis failures included), on the page and in the settings form.
- The icon sets load once at a time (a redis lock), stop at a rate limit,
  and each request gets at most half of the time left, so the whole stays
  near the 20 s budget. The map is kept 10 s in the process, so a keyboard
  does not read it from redis once per button.
- Bot API calls with the panel's token are one helper (panel_api), shared by
  the Telegram Bot page and the icon sets.
- A stale Settings tab: any setting that is in some panel's form is skipped
  with a warning, hidden and unknown keys are refused (one rule, no list to
  keep in step with get_config_form). Emptied categories leave the page.
- Icon sets that are not text get their own message.
- The icons card is drawn once on the Telegram Bot page._

* Fix(tgbot): icon sets fetched with the panel's token, bounded, and saves report what was skipped. 
  _- The icon sets are asked with the panel bot's saved token (not the worker's
  bot object, which may hold an old token, nor an agent's bot) and a short
  timeout, within 20 s in all. A blocked Telegram or a rejected token stops at
  the first try; a set that fails for a while (rate limit, a Telegram error)
  only skips that set, and such a map is kept 5 minutes instead of a day.
- Saving the icons on the Telegram Bot page no longer asks getMe first; the
  count of icons found is extra and a failure there never fails the save.
- Separate messages for icon sets that are too long and for a bad name.
- A Settings save answers with "saved" and "skipped"; the page drops skipped
  fields (also after a 422) and shows "saved" only when something was saved.
- Settings that are in the form only on some panels (the Telegram Bot page's,
  parent_panel, the ones a parent hides) are skipped with a warning when a
  stale tab sends them; hidden or unknown keys are still refused.
- Changing the bot token lets the icons be tried again at once._

* Fix(tgbot): icon settings save fast without Telegram and follow one set of rules. 
  _- Saving on the Telegram Bot page checks the icon sets only when Telegram
  answers getMe (short timeout); a blocked Telegram or a rejected token
  stops the set lookup at the first failure, is not cached as "no icons",
  and is not asked again for a minute.
- The icon sets are cleaned and checked by one helper (icons.clean_sets)
  on the page and in the settings form (a node edits them there), and both
  paths lift a refusal after a save (icons.settings_changed).
- The page's settings are one list next to the keys
  (TELEGRAM_BOT_PAGE_SETTINGS); only they are skipped by a stale Settings
  tab, any other key not in the form is refused as before.
- The skip warning names the settings by their labels, comes with the
  fresh form when nothing else was saved, and also with a 422.
- The icons card is on the page before a token is set too._

* Fix(settings): bot icon options stay in Settings on nodes, and a stale tab still saves. 
  _- A node has no Telegram Bot page but may run its own bot: the two icon options
  are kept in its settings form (settings_form.on_telegram_bot_page).
- The Telegram Bot page shows the icons card also when Telegram cannot be
  reached or rejects the token.
- Saving from a Settings tab opened before a setting left the form saves the
  rest and warns to reload, instead of refusing the whole save._

* Fix(settings): the bot icon options only on the Telegram Bot page, not in Settings too. 
  _"Animated Bot Icons" and "Bot Icon Sets" are set on the Telegram Bot
page; the settings form showed them a second time under Telegram
Configs. Both pages are super admin only and the options are global
(the panel's one bot), so the settings copy goes (category hidden: the
values, the bot and backups are unchanged)._

* Merge pull request #296 from Hiddify-Official/fix/user-page-css-order. 
  _fix(user-page): blue buttons show as empty white boxes ("Get Link", "Copy Link")_

* Fix(user-page): blue buttons no longer show as empty white boxes (stylesheet back in <head>) 
  _The launch screen (28c6df430) moved the user page's stylesheet to the end
of <body>, after the styles MUI adds to <head> at runtime. Tailwind's
base rule (button { background: transparent }) then won over MUI's
button colour: "Get Link" / "Copy Link" showed white text on white.

The stylesheet is back in <head> (before MUI's runtime styles), loaded
with media="print" so it does not hold up the launch screen and switched
on when loaded; the app starts after it (no unstyled flash), its code
fetched meanwhile (modulepreload)._

* Merge pull request #295 from Hiddify-Official/feat/log-messages-tone. 
  _fix(apply): logs no longer look like the panel failed ("Errors" in red)_

* Fix(apply): logs no longer look like the panel failed ("Errors" in red) 
  _Every service has a stderr log (*.err.log), and most programs write
warnings and ordinary messages there too. The Logs list showed each of
them with a red "Errors" pill and a red tile, so a healthy panel looked
broken.

- Titles read "Hiddify Panel Error" / "Hiddify Panel Output" (word order
  per language: "خطای Hiddify Panel"), tiles keep the service's colour.
- "Error" (or the title of any log) and a red count ("3 errors") show
  only when the log has real errors from the last 24 hours. The server
  reads each log's tail (colour codes stripped) for ERROR, CRITICAL,
  FATAL, tracebacks (chained ones count once), panics, haproxy alerts
  and syslog priority, Go fatal errors, xray and apt errors; routine
  network trouble of one connection (EOF, resets, timeouts) is ignored.
  A line is recent by its own time (offsets honoured), else by lying in
  the bytes written in the last 24 hours (each file's size remembered
  hourly in redis), so an old error in a busy untimed log never looks
  new. Results are reused while a file does not change.
- Messages name a log as a log ("WARP error log").
- Texts in all 28 languages; behavioural tests._

* Fix(admins): Traffic Unit in Title Case. 

* Fix(admins): the dimmed page fades out last, the sheet first. 

* Fix(admins): the sheet closes together with the dimmed page behind it. 
  _The sheet's own opening animation also replaced PrimeVue's closing one
(it played the way in again), so the sheet stayed while the page behind
it brightened. The spring now runs on the enter class only, and the
sheet leaves in 0.2s, with the mask._

* Style(admins): cards keep their edge under the mouse. 
  _A row's hover grey matched the lighter sheet, so the card faded into it.
Cards get a lasting hairline and soft shadow, and hover is a faint blue
tint on the card._

* Style(admins): the sheet's close button keeps its circle on the lighter background. 

* Style(admins): a lighter sheet and fields in the light theme. 
  _iOS's #f2f2f7 grey and its field fill read dark next to the panel's light
blue: the sheet is a very light cool white, the fields barely filled with
a faint hairline edge. Dark mode unchanged._

* Feat(admins): the admin form as an iOS 27 sheet; double click selects a number. 
  _- the dialog is an iOS sheet: the grouped background, rounded cards for
  each part, section headers and footnotes outside them, filled fields
  without borders, a gradient icon tile, permissions and Advanced as
  disclosure rows that fold softly, green switches, a frosted bar with
  Save in Apple's blue, the iOS spring as it opens; light and dark
- a double click anywhere in a number box selects the whole number
- the traffic is always written out under its field (1 GB, 512 MB, 2 PB)_

* Fix(admins): review of the traffic field. 
  _- the unit follows the number when the field is left (or after − / +),
  never while typing: a pause between digits no longer changed the number
  under the finger (1500… became 1.465 TB, 0. became 0 GB)
- TB only when the amount is exact there (1536 GB: 1.5 TB; 1500 GB stays
  GB with "≈ 1.46 TB" under it), so an edit in TB never shifts the value
- the switch gives the number shown that unit (2, then TB: 2 TB)
- the hints round so their number is allowed (Up to: down, At least: up),
  in the interface's digits and units; the readout too
- 0 in the traffic limit is no limit, as the server reads it (checked
  against the parent's room like an empty field)
- the traffic field takes a row of its own (the online field is gone)_

* Fix(admins): limits keep what was typed, 1 TB is 1024 GB, the traffic in words. 
  _- a limit typed below what is in use (or above the parent's room) stays
  as typed and the field says why ("At least 203 (already in use)");
  it was silently raised to the minimum on leaving the field (1 became
  203). NumberStepper gets clampOnBlur (on by default)
- 1 TB = 1024 GB, as the panel counts sizes elsewhere
- under the traffic field, the amount in the unit it reads best in when
  that is another one (0.5 GB: 512 MB; 2048 TB: 2 PB)
- Max Online Users leaves the form (never enforced): an edit no longer
  sends it, a new admin still gets the creator's own; the admins list
  keeps its online column_

* Feat(admins): a GB / TB switch on the admin's traffic limit that follows the number. 
  _The Max Used Traffic field gets an iOS segmented GB / TB switch
(TrafficInput). It is smart: once the admin pauses after changing the
number, it moves to the unit the number reads best in (1000 GB becomes
1 TB, 1.5 TB stays, 0.5 TB becomes 500 GB); a unit picked by hand is
kept until the number changes. An admin with 2000 GB opens as 2 TB.
The value sent stays in GB (1 TB = 1000 GB, as people count it).
NumberStepper gets an #end slot and sync()._

* Fix(admin): drag sound suspended after 30 s idle; ambient on iPhone. 
  _- An open AudioContext keeps the audio hardware awake (battery). After 30 s
  without a press, a key or a drag click it is suspended (not closed); the
  next press wakes it (pointerdown counts in Safari).
- iPhone: the page's audio session is ambient, so the clicks mix with music
  playing in another app and never pause it (silent on the silent switch)._

* Chore(admin): drop unused translation keys. 
  _domains.moveUp, domains.moveDown (the up/down buttons are gone) and
users.layout.drag (a copy of dragHandle): read nowhere, in 28 languages._

* Fix(admin): review fixes for the drags and the haptics. 
  _- Outbounds, domains: the handle keeps the focus after an arrow-key move (the
  row is taken out and put back, the browser dropped it), and the arrow keys
  do nothing while a row is dragged.
- Users: live data waits while a user is dragged (its rows were measured at
  the pick-up), and is dropped after a taken drop (it carries the old order);
  rows under the table's sticky header take no part in a drag.
- useDragSort: lostpointercapture ends only its own drag (pointer id); the
  non-passive wheel listener only when the items sit in an inner scroller;
  the landing offset is one value, not a Map.
- haptics: nothing attached on a desktop; no iOS label over a submit button
  (it would take the form's submission); buzz() takes a pattern too._

* Fix(admin): a nearly stopped audio clock is told on the first check. 
  _Compare how far the clock moved with the time that passed (it is noted when
the sound starts running too), so the first activation after a sleep already
remakes a silent context._

* Fix(admin): drag clicks as ready-made sounds; a stuck sound is remade. 
  _- The clicks were oscillators with gain ramps scheduled 5 ms ahead of the
  audio clock: when the clock lags the output (Bluetooth, just resumed) the
  short clicks lost their start or all of it. They are now short AudioBuffers
  made once per context and started at once.
- Their body was 120-220 Hz, which laptop speakers hardly play; it is in the
  middle range now (600-1100 Hz), the pass tick a little louder.
- In every activation the context is checked and remade when stuck: a resume
  that never takes (suspended), interrupted, or running with a clock that
  stands still (after sleep or an output change).
- webkitAudioContext for older Safari._

* Fix(admin): a press wakes the drag clicks too (Safari counts it) 
  _Real Safari 18 on a Mac starts an AudioContext from a pointerdown, so the
press that picks an item up now also makes a fresh one when Safari left the
old one interrupted (the page was left): the pick-up is heard, not only the
drop._

* Fix(admin): drag clicks ready from the panel's start (no late first click in Safari) 
  _The listeners that wake the sound came with the list pages' chunk, so the click
that opened the page (the menu) did not ready it: Safari woke it only at the
pick-up and the first click came about 0.25 s late (measured in Safari 18 on a
Mac). main.ts installs them now._

* Fix(admin): drag clicks keep to Safari's audio rules (silent again before) 
  _Safari starts a sound context only from a full activation (a click, a key, a
press let go), a moment later, and leaves it interrupted when the page is left.
The clicks closed and remade the context at the pick-up and the drop, which
Safari then never started, tied the waiting click to the closed one, woke only a
suspended context (not an interrupted one) and dropped clicks after 0.6 s: drags
were silent. Now the context is opened, woken or remade only in a real
activation, never closed in a drag, and the last click asked for while it does
not run plays when it runs (statechange), up to 3 s later. A test plays Safari's
rules (headless browsers don't)._

* Fix(admin): drag clicks heard again in Safari after the page was left. 
  _Safari stops the sound when the page is left and starts it again only from a
full user activation; clicks asked for meanwhile were dropped, so a drag after
coming back was silent. Every click, key or press let go in the panel now wakes
the sound, and a click asked for while it wakes up waits for it (the last one
only, for up to 0.6 s): no pile-up, no silence._

* Fix(outbounds): no more up/down buttons on the rows; the handle takes the arrow keys. 
  _The rows' up/down buttons dated from before the handle could be dragged
everywhere: now that it can, they were only clutter. The handle is focusable and
moves its row with the arrow keys, as the domains' handle does. The hint above
the list says drag only, and the buttons' texts are gone._

* Fix(admin): third review fixes for the drags. 
  _- a drag ends (put back) when its handle loses the pointer or an item leaves the
  page under it (a live refresh of the users removed it): it no longer stays stuck
- after a drag the windowed card list reads the scroll again (it auto-scrolled
  while held: part of the list stayed blank)
- in the virtual users table only the rows on screen take part (not the ones
  mounted out of sight above and below its box)
- a press on a handle while the last drag lands selects no text and scrolls
  nothing
- a touchscreen laptop (desktop Chrome has a vibrate that does nothing) gets the
  clicks, not a silent buzz
- the sound is no longer closed after a while: that made a long drag silent
- the unused DRAG_SETTLE_MS export is gone_

* Fix(admin): second review fixes for the drags and their feedback. 
  _- a cancelled drag glides back (the moved item let go its translate after it was
  no longer held on screen; it jumped)
- the landing lasts until the slowest glide is over (320 ms): the items no
  longer jump the end of it
- no new drag while the last one lands (its places were measured mid-glide)
- a scroller inside the page that holds the items (the virtual users table) has
  its wheel held during a drag: its rows can't come and go under it
- the placing at the drop gives no pass or knock on top of the drop's feedback
- useDragSort only moves items straight on their elements now (the per-frame
  state mode was unused): no "direct" option, no duplicate "placed", the locked
  count taken once per drag
- with a mouse the sound is closed after 4 s without a drag
- one iOS check (usePwaInstall's)_

* Fix(admin): review fixes for the drag feedback and the haptics; outbounds on useDragSort. 
  _- clicks asked for while the sound is not running are dropped, not queued (they
  played all together at the drop); promise rejections caught
- the sound is opened only where it is played (a mouse, or a phone that cannot
  buzz): an Android phone no longer keeps an idle AudioContext
- the iOS switch trick is gone from the drag (no haptic on current iOS, and its
  synthetic click closed open menus); isIos/canBuzz/buzz come from haptics.ts
- a knock against a pinned item is not cut by a pass buzz of the same moment
- the drop places the item once more at the last pointer position (a release in
  the frame of its last move landed one place short)
- a disabled or loading Apply button's see-through label takes no tap
- outbounds use useDragSort (direct, with onPlace for the number and the arrow)
  instead of their own engine: one drag engine for users, domains and outbounds_

* Merge branch 'feat/toggle-haptics' into feat/drag-feedback. 

* Feat(admin): a light tap felt on phones for the on/off switches and Apply. 
  _As iOS does for its switches: flipping one of the panel's switches, or pressing
Apply, gives a light tap. Android: a very short buzz from the user's change or
press. iPhone (no vibrate; since iOS 26.5 only a real tap on a system switch is
felt): the switches' hidden input becomes a system switch (PrimeVue pt, only on
iOS), and Apply carries a see-through label wired to a hidden switch, so the
finger's tap is felt and still reaches the button. Nothing on desktops, nothing
when a switch changes by itself._

* Feat(admin): an iPhone gets the drag clicks instead of a buzz. 
  _Safari on iPhone has no vibrate, and since iOS 26.5 the switch haptic answers only
a real tap on the switch, never a drag: the pick-up and the rows passed gave
nothing. Phones that cannot buzz now get the same soft clicks as a mouse (resumed,
not recreated, in a touch press; silent when the phone is on silent). Android keeps
its buzz._

* Fix(admin): drag clicks recover a stopped audio context in Safari. 
  _Safari can leave the audio context stopped (another tab, the Mac asleep) and
resumes it only from a gesture; the clicks then stayed silent. On the pick-up
and the drop, both presses, a stopped context is replaced by a new one made in
the gesture._

* Merge branch 'fix/domains-drag-smooth' into feat/drag-feedback. 

* Perf(users): the dragged row or card gets its own layer while it moves. 

* Fix(users): dragging a user is smooth too (direct moves, no table render per frame) 
  _The users table re-rendered every frame while a row was held (about 30 frames a
second with a slow CPU). It now uses useDragSort's direct option, as domains do.
Safe on the windowed card list: the window holds still while an item moves, and
only the rows/cards on screen take part._

* Fix(admin): drag clicks play in Safari; the pass tick is audible. 
  _Safari starts sound only from a full user activation, not from the press that
picks an item up, and the clicks were dropped while the context was not running.
The context is now opened on the first click or key anywhere, and a click asked
for before it runs plays once it does. The pass tick has a little more body. The
hidden iOS switch sits on screen (unseen), where iOS may want it._

* Feat(admin): reorder handles give feedback: a buzz on phones, soft clicks with a mouse. 
  _Picking an item up by its handle buzzes the phone, and each row it passes gives
a lighter buzz (navigator.vibrate on Android; the iOS 18 switch tap on iPhone).
With a mouse the same moments make soft clicks synthesized in the browser (Web
Audio, no sound file): a click on pick-up, a quiet tick per row passed, a rounder
one on the drop. Users, domains and outbounds. Only on those moments, never per
frame: the drag stays as smooth._

* Merge branch 'fix/outbounds-drag-smooth' into feat/drag-feedback. 

* Fix(outbounds): no render at all while a row is dragged (no hitch at each new place) 
  _When the place changed the list still rendered once, and a render of the
TransitionGroup measures every row and runs its own move animation over the rows
sliding aside: a short freeze each time the row passed another. The rows that
stand aside, the numbers and the arrow are now set straight on the elements; the
state takes the place once, at the drop, with the same values._

* Fix(outbounds): dragging a row is smooth (no list render per pointer move) 
  _Each pointer move set the drag offset in reactive state, so the whole list
re-rendered, and the list is a TransitionGroup that measures every row on each
render: several layouts per frame, a laggy drag. The dragged row now moves
straight on its element, at most once per frame, and the list renders only when
the place it would take changes; on release it settles through its binding as
before. Same behaviour as the users list._

* Fix(domains): dragging a domain is smooth (no list render per frame) 
  _useDragSort set a new offsets map every animation frame, so the list
re-rendered 60 times a second while an item was held, still or not. The domains
list is a TransitionGroup of rich rows, which measures every row on each render:
about 9 frames a second. A new direct option moves the items straight on their
elements (the held one each frame, the others when the place changes) and lets
the state take the result once, at the drop. Domains use it; the users list (a
virtual list, smooth already) is unchanged._

* Merge pull request #290 from Hiddify-Official/feat/action-confirm-ios. 
  _feat(apply): iOS-style action alert that waits while another runs_

* Merge branch 'dev' into feat/action-confirm-ios. 

* Merge pull request #291 from Hiddify-Official/feat/live-test-ios. 
  _feat(admin): iOS redesign of the Live Connection Test_

* Feat(admin): iOS redesign of the Live Connection Test. 
  _The Apply page's Live Connection Test dialog, redesigned in the iOS style
and made clearer:

- A state card (Connected / Connecting / Offline) with the way and the
  last round trip; a segmented control for the way (Automatic, HTTP/3,
  HTTP/2, WebSocket) that a finger can slide, moved on a spring
  (shared/composables/useSegmentDrag, also used by the dashboard's chart
  view switch); the server's facts as small tiles.
- Test cards with living vector glyphs (LiveGlyph): latency with a chart
  and its top value, throughput with a verdict, a speed meter and what
  it means, server push, change notification, node feed (any size up to
  the server's 5000), nodes with breathing status lights.
- Clear results and errors: diagnosis cards in plain words (why the way
  was not taken, what to do), result boxes coloured by quality.
- Busy buttons stay busy (and focused) while a test runs; Ping (Every
  Second) and Server Push can be stopped; a download cannot (the server
  cannot recall it) and gets a time limit for its size.
- live.ts: the channel's issue per attempt; only a big download holds
  the heartbeat back; offline drops and online reconnects at once.
- live/debug.py: downloads up to 32 MB; node last_seen in UTC.
- Translations for the new texts in all 28 languages._

* Merge pull request #292 from Hiddify-Official/fix/log-narrow. 
  _fix(apply): logs readable on narrow screens_

* Fix(apply): logs readable on narrow screens. 
  _Console output is written for a wide terminal; on a phone the log broke
it apart: aligned columns (service, state) lost their alignment and the
state dropped under a gap, separator lines wrapped onto two lines, and
wrapped lines continued at a fixed indent.

The log now measures how many characters fit across it (and again on
resize; from layout, so a dialog's opening animation does not skew it):
- consecutive lines in columns form a table: kept as written when it
  fits, its padding closed up evenly when not (columns stay aligned, at
  least 2 apart), drawn as ordinary wrapped lines when even that does
  not fit, so a line never runs past the edge;
- separator lines stay on one line;
- a wrapped line continues under its own text (indent capped at 40%).
Spaces stay in the text, so copy and find see what the server wrote.
CJK/emoji count as 2 cells, tabs run to the next 8._

* Merge pull request #293 from Hiddify-Official/feat/status-summary. 
  _feat(apply): Check Status shows its summary right away, animated_

* Feat(apply): Check Status shows its summary right away, animated. 
  _After Check Status, the summary card (all services running, or how many
are down) appears on its own; the rest (public address, WARP, services,
raw log) stays behind Show Details.

- Its ticks fill one after another, each in its service's tone: green
  running, orange on its way (activating, reloading, refreshing...), red
  failed or stopped (a short shake); one tone drives the ticks, the card,
  the counts and the detail rows.
- Only starting services: an orange card, "N Service(s) Starting"
  (new text in all 28 languages).
- Shown only for a complete list (status.sh prints its closing rule after
  every service answered), so a check cut short never reads "all
  running"; read out to screen readers; reduced motion respected._

* Merge pull request #294 from Hiddify-Official/fix/fresh-install-init-db. 
  _fix(install): fresh installs no longer fail at 9% (NoneType .id)_

* Fix(install): fresh installs no longer fail at 9% (NoneType .id) 
  _A fresh install of the dev version stopped at 9%: every panel start
(init-db, the config reader) crashed with
"AttributeError: 'NoneType' object has no attribute 'id'" and, the db
version never saved, started the migration from zero again.

Cause: one_super_admin(), added to the end of migrate(), reads a setting
(is_child -> hconfig -> Child.current().id) before the root child row
(id 0) exists; on a fresh database that row is created only after
migrate() returns. Upgrades did not crash but ran it before the old
versioned steps, which then reset the capabilities of admins already
turned into agents (from db versions below 187/204).

- Settings default to the request's child, else this panel's own (0),
  without a query; parent_panel is read as the root's own setting.
- The root child is created right after migrate() adds the columns.
- one_super_admin() runs once after every versioned step (_v214 no
  longer converts mid-loop), and on the up-to-date path.
- current_db_version(): 0 only for a fresh database; other errors are
  raised instead of rerunning old migrations on live data.
- Each step's db version is saved in the same commit as the step.
- One process migrates at a time: a per-database MySQL named lock on its
  own connection (the read's transaction ends before waiting).
- A fresh database skips migrate()'s fixes for old schemas (no duplicate
  indexes); the old sqlite import keeps the root child's unique id.
- Behavioural tests on SQLite._

* Feat(apply): iOS-style action alert that waits while another action runs. 
  _Update, Reinstall and Restart Services asked with the generic danger
confirm, and nothing stopped two of them from overlapping: an alert
already open kept its yes on when another action started elsewhere, and
the server does not refuse a restart during an update or a reinstall
(restarting every service mid-update can leave it half done).

- ActionConfirmDialog: an iOS alert with a vector glyph tile in the
  action's colour that moves gently (still with Reduce Motion), the
  title, what happens, how long it takes, a wide button in the action's
  colour and Cancel; named and described for screen readers.
- While another action runs, the confirm cards stay tappable and the
  alert opens with its button off (aria-disabled) and a notice saying
  which action runs and that the button turns on by itself; it follows
  the live state (fades away when that action ends, appears if one
  starts while the alert is open). apply.busyTitle / apply.busyText in
  all 28 languages.
- One source for what runs now (busyAction from the action being
  started, this page's run, or the live feed's running list; HTTP
  answers older than the latest live push are ignored). This page's run
  counts as over when its panel hears the end, or after the server has
  not reported it for 15 s in a row. Card spinners and disabled states
  follow it; ?run=<heavy action> opens the alert even while busy._

* Merge pull request #289 from Hiddify-Official/feat/ip-domains-mode-colors. 
  _feat(dashboard): IP sheet domains in their mode colours_

* Fix(dashboard): review fixes for the IP sheet's domain colours. 
  _- The kept answer shows at once but a fresh one is always fetched and
  replaces it (the server keeps the IP lookups itself): a domain added,
  or one changed to Reality in Domains, no longer shows stale for days.
  A failed refresh over a kept answer shows no error.
- Answers kept under older storage keys are removed.
- Of two domains with the same name and mode, the one on a real
  certificate wins, then the older one (no longer the query's order).
- Each domain's look is worked out once per answer (a computed), known
  modes come from KIND_META instead of a copied list, and the comment
  on the fake-TLS colour says why it is red here._

* Fix(dashboard): drop IP-sheet answers kept from before the domain colours. 
  _The sheet keeps the IP-info answer in localStorage until the next lookup
(up to a week). An answer kept before domain_modes / domain_tls existed
showed every domain in the old blue (seen in the installed iPhone app).
The storage key moves to v5, so those answers are fetched again._

* Feat(dashboard): direct domains on fake TLS or Reality stand out in the IP sheet. 
  _Every direct domain was green, whether it was the server's own or a
fake-TLS / Reality front for another site. The IP-info API now also sends
each domain's TLS mode (domain_tls), and a direct domain on fake TLS is
red (with the fake icon), on Reality violet (with the Reality icon, the
colour Domains uses for it); the tooltip reads e.g. "Direct · Reality"._

* Feat(dashboard): the IP sheet's domains in their mode colours. 
  _"Domains on This Server" showed every domain as the same blue capsule.
The IP-info API now also sends each domain's mode (domain_modes), and
the sheet shows each domain in its mode's colour and icon from Domains
(KIND_META): direct green with a server, CDN orange with a cloud, relay
cyan, worker amber, sub-link blue; the mode's name is its tooltip. A
domain whose mode is unknown (an older panel) keeps the old look._

* Merge pull request #288. 

* Fix(menu): one Telegram Bot entry per admin, not two for the super admin. 
  _The server menu added a "Telegram Bot" item that opens the bot to link
the admin's Telegram (tg://...start=admin_<uuid>). For the super admin
admin_v2 already shows a "Telegram Bot" entry in Settings (the bot's
settings page, which has the same connect link), so they saw two entries
of the same name. The link is now left out for the super admin; other
admins and agents, who do not get the settings page, keep it._

* Merge pull request #285. 

* Fix(admin): update check matches what Update installs; review fixes. 
  _- Each channel is measured against what its Update installs
  (scripts/update.sh): release against the latest release, beta against
  the latest pre-release (GitHub's own flag, as the installer reads it),
  develop against nothing (it updates to the dev branch, not to a tag),
  with its own text instead of "latest version". The Release changelog's
  base uses the same flag.
- One look at GitHub at a time (a Redis lock), "Check now" at most once
  a minute, 6 s timeouts: open tabs and repeated clicks no longer spend
  the unauthenticated rate limit or hold several workers.
- An older status request coming back after "Check now" no longer puts
  back a stale answer.
- The changes are asked with the version the page shows; a newer one on
  the server answers 409 and the page reloads the versions.
- Track icons and colours come from Settings' Package Update Mode;
  the channel chip says Release / Beta like the cards; "last checked"
  moves on while the page is open._

* Fix(admin): Changelog uses GitHub's own tag names, reads 100 releases. 
  _- The compare uses each version's tag as GitHub has it (a tag spelled
  differently from its normalized version no longer fails), and the
  stored answer of an older panel is asked again.
- The releases list reads 100 entries, so the release before the latest
  is found even after many betas.
- Switching to a track with no version while another loads no longer
  leaves the loading shimmer on.
- Drop the unused apply.version.newAvailable text._

* Feat(admin): Release and Beta only, no Develop track. 
  _The Update card and the Changelog show the latest Release and Beta only:
no Develop tab, no Develop or installed-build cards, and the API no
longer asks GitHub for the dev branch (track is release or beta)._

* Feat(admin): Changelog per track (release, beta, develop), no comparing. 
  _- The Changelog shows what changed in one version, not a comparison the
  admin picks: a release since the release before it, a beta since the
  version before it, develop since the latest tag (its newest commits).
  The API takes ?track= and picks both ends itself, so no version from
  the request reaches the GitHub URL.
- Buttons on top, always left to right in every language: Release
  (green), Beta (orange), and Develop (red) only on a develop install
  (the develop channel, or a panel installed from a commit, shown as DEV;
  it cannot be chosen in the panel).
- Update card: Release and Beta; a develop install shows four cards:
  Release, Beta, Develop (the dev branch's newest commit) and the build
  it runs. "Pre-release" is now "Beta"; beta is orange in Settings too.
- The Changelog row's icon is alive: its list writes itself row by row,
  a star twinkles, the violet tile drifts and a sheen passes over it.
- In the installed app the dialog stays below the status bar band that
  iOS blurs (it was tall enough to reach it and looked blurred)._

* Feat(admin): release and pre-release side by side, and a Changelog. 
  _The maintainer asked the Update card to show the difference between the
pre-release (dev) and the release.

- The version API also returns the latest release, the latest pre-release
  (while it is ahead of the release) and the release before it.
- New GET /api/v2/admin/panel-version/changes/?base=&head= (super admin):
  GitHub's compare of the two tags, commits grouped by their Conventional
  Commits type (feat, fix, perf, style, other); merges and release chores
  left out. Only versions GitHub listed are accepted; each pair is kept a
  week in Redis. The release notes on GitHub are empty ("Error in change
  log"), so the commits are the changelog; real notes show when present.
- Update card: the two tracks as two cards (the channel the panel follows
  lit in its colour, Installed / Your channel tags) and a Changelog row.
- Changelog dialog: a segmented control (your update, pre-release vs
  release, latest release), the two versions with the jump between them,
  count chips that filter the list, grouped rows with scope, commit and PR
  links, a shimmer while loading, a retry on error.
- The version box uses the theme-coloured HiddifyLogo; the fixed blue SVG
  is removed.
- The card's and the bell's texts in all 7 languages._

* Feat(admin): version box in the channel's Settings colour. 
  _The channel label and the up-to-date check take the Package Update Mode colour
and icon from Settings: release green, beta amber, develop red (develop added).
Develop is its own channel on the server (pre-releases too)._

* Feat(admin): the version box shows the panel's own blue hexagon icon. 

* Fix(admin): Update and Check side by side on desktop too. 

* Feat(admin): update check beside the Update button; version box in the iOS style. 
  _- Check for Updates sits beside Update (half each on a phone)
- The version box as iOS's Software Update: the panel as an app (icon, name,
  version, channel), the check's answer under a hairline, a footnote with the
  daily check_

* Feat(admin): check for a new panel version, and a green bell dot for it. 
  _- API panel-version/: the latest hiddifypanel release on GitHub (releases only on a
  release install, pre-releases too on beta) against this panel; kept 24 hours,
  ?force=1 asks again
- Update card on the Actions page: the current version and channel, a Check for
  Updates button, and the answer under the version (the new version, or the
  latest version)
- The bell gets an update notice (old version -> new version, a link to Update)
  and a green blinking dot beside the red one
- Vector icons that move: rising arrow, drawn check, turning arrows_

* Merge pull request #280. 

* Fix(i18n): the new admin panel's missing texts in every language. 
  _Burmese, Portuguese, Russian and Chinese lacked about 1530 admin_v2 texts each; the other 22
languages lacked 523 (admin_v2 and settings). Translated for ordinary users, matching each
file's existing words; placeholders, plural forms and HTML kept._

* Fix(i18n): Persian for the Live Connection Test dialog. 
  _Its 61 texts (adminV2.wsTest) and adminV2.common.close were only in English._

* Merge pull request #273. 

* Fix(admin): dialogs stay below the status bar in the installed app. 
  _In the installed app iOS blurs the status bar and a band below it (the
panel's --safe-top, which the top bar already grows by). A tall dialog,
centered on the whole screen, had its title in that band, blurred. The
dialog mask now keeps that strip free (padding-top: --safe-top, 0 in a
browser tab); the full-screen dialogs (maximized, the users' and inbox's
send-message windows on a phone) fill what is left instead of 100dvh._

* Merge pull request #271. 

* Fix(admin): tooltips opened by a tap close on page scroll too. 
  _The dashboard tiles' card (a tooltip shown on focus) stayed over the
scrolled page on iOS. Tooltips are now closed with the other overlays:
the focused element is blurred and the tooltip leaves the page at once._

* Fix(admin): close open overlays as soon as a finger drags the page. 
  _On a phone the overlay rode along with the page until it had scrolled
24 px. A finger dragging the page (8 px, outside the overlay) now closes it
at once, before the page moves; a drag inside the overlay keeps it open.
The page-scroll fallback (wheel, keyboard) closes after 8 px._

* Fix(admin): close open menus and popovers when the page scrolls. 
  _PrimeVue closes an overlay when a scrollable element around its button
scrolls, but never listens to the page itself, and the panel's pages scroll
the document. So an open overlay stayed open while the page moved: the
appearance and notifications popovers of the fixed top bar slid away from
their buttons, a select list or row menu scrolled off the screen. One
page-wide listener now closes any open PrimeVue overlay once the page has
scrolled 24 px (the way PrimeVue closes on a tap outside), after a short
grace for the browser's own scroll while an overlay opens._

* Merge pull request #260. 

* Fix(admins): no parent call from a node's bell (agents never sign in there) 
  _On a node only its super admin signs in (agents get 403 and use the
parent panel, where their quotas change), so the parent call could not
run and only cost a blocking request per poll._

* Fix(admins): quota notice review fixes. 
  _- A node panel's bell asks the parent for the agent's notices (they are
  written where the quota changed), with the agent's own key.
- The time goes out with the server's offset, so another time zone shows
  it right.
- Notices older than the 30 days shown are deleted when new ones come.
- Quota changes through /api/v1 admin_user also make notices.
- A limit set where there was none shows as a cut (warn), not green._

* Feat(admins): quota notice texts in every language. 

* Feat(admins): the bell tells an agent when its quota is raised or lowered. 
  _A new quota_notice table (migration 216): when an admin above an agent
gives it, raises or lowers its users, active users or traffic quota
(Admins page, legacy /admin_user/, Telegram bot, or creating it), that
agent alone gets a notice: who, how much, and what it has now. Its
parent and sub-agents get nothing. GET /admins/me/quota-notices/ lists
the last 30 days; the top bar's bell loads them every 2 minutes and when
the tab comes back._

* Fix(admins): quota review fixes. 
  _- Users page edit: no autoflush in the whole field apply, so a raise is
  counted once even when the owner lookup runs first.
- A reset of a sub-admin together with a raise of its traffic quota needs
  both from the parent; a sub-admin without a traffic limit of its own
  needs nothing (its spending already counted there).
- Legacy PATCH /user/ moving and enabling a user checks the new owner's
  active-user quota.
- An agent without a traffic limit of its own always moves its spending
  up on reset (its periodic reset could free its parent's quota).
- Moving a sub-admin between parents that share one quota holder counts
  its quota once.
- Admins page: an admin without a limit of its own shows what its holder
  has left; the form counts what an unlimited one uses.
- Legacy admin API keeps the max_online_users cap.
- quota_used loads a branch with a few queries whatever its depth.
- Telegram bot: a new agent under a traffic-limited creator gets up to
  10 GB of what is left; nothing left, no new agent.
- Unused excluding_user_id / skip_ids removed._

* Fix(admins): a user with no traffic needs no traffic quota. 

* Feat(admins): a deleted sub-admin's users go to the admin above it (texts) 
  _The delete dialog says so in every language; the bot's unused
am_at_your_limit text is gone._

* Feat(admins): a sub-admin's quota leaves its parent's at once. 
  _Reservation model for max_users, max_active_users and
max_total_usage_GB: an agent's quota is used by its own users (traffic:
their limits plus what it spent) and by the quotas it gives its
sub-agents. What it has left is exactly what it may still give, and
every check looks at the owner of the change only (or the first agent
above it with that limit).

- Creating, raising or moving a sub-agent needs that much left in its
  parent; lowering it stops at what it already uses (Admins page, legacy
  /admin_user/, Telegram bot).
- Users: create, enable, bulk enable and moves count against the owner's
  quotas, not the caller's chain.
- Deleting a sub-agent hands its users and spending to its parent (only
  the unused part of its quota comes back). A manual reset of its count
  is given again out of the parent's traffic; its own reset period is not
  (a quota per period).
- Admins page: quota_used / quota_left per admin; the meters and the
  form's limits (up to what the parent has left, down to what is used)
  read them._

* Fix(admins): every way of giving traffic out counts, once. 
  _- Telegram bot bulk actions: more data, renew and reset only while they
  fit the admins' traffic limits, and a reset spends what it wipes.
- Legacy POST /user/ with no usage_limit_GB checks the default limit the
  user gets, not 0.
- Users page edit: the limit/owner change is counted once (no autoflush
  into the sums before the check).
- Legacy PATCH /user/ moving a user and wiping its usage spends it on the
  owner it was checked for.
- Periodic admin resets run deepest first, so a sub-admin's spending
  never lands in its parent's new period.
- Bot admin card shows the traffic given out against the limit; unused
  traffic_left_GB removed._

* Feat(admins): an admin's traffic limit counts the traffic it gives out. 
  _max_total_usage_GB counted only the traffic users used. An admin over
its limit could still reset users, raise their data or add GB in bulk,
and giving a user more data never touched the admin's limit.

Now the limit is the traffic an admin (with its sub-admins) gives out:
its users' data limits, plus what users used before an admin reset,
renewed or deleted them (AdminUser.spent_traffic, migration _v213).

- New users, a higher limit, a usage reset, a renew, bulk "add data",
  bulk reset, bulk create, moving a user to another sub-admin, the
  Telegram bot and the free test must fit in the traffic left under
  the admin and every admin above it. Lowering a limit is always fine.
- The users an admin has keep working until their own data or days
  end; turning one on again gives nothing more, so only the active
  user limit applies.
- An admin's periodic reset starts its count again; what it spent
  moves up to its parent, as does a deleted sub-admin's, so resetting
  or deleting sub-admins frees nothing for the admins above.
- Users periodic resets are not counted (not given by an admin).
- The Traffic meter (Admins page, My account) shows the traffic given
  out._

* Merge pull request #257. 

* Refactor(admins): migration 214 below 212, no MAX_DB_VERSION bump. 
  _latest_db_version scans above MAX_DB_VERSION, so the bump is not needed;
this PR and #260 (migrations 215, 216) then merge in either order._

* Fix(admins): legacy edits keep a sub-sub-admin's parent; old admin rows filter as agents. 
  _- PATCH /admin_user/ by an agent no longer moves the edited sub-sub-admin
  under the agent: the parent changes only when it is sent, and only to
  the agent or one of its sub-admins (never under the admin itself).
- The Admins page's role filter counts an old admin row (a node whose
  parent is not updated yet) as an agent._

* Refactor(admins): leave the role tag line as it was (no change it needs) 

* Fix(admins): roles stay the parent's on node registration; one super admin on every start. 
  _- A node's register no longer sets mode, capabilities or can_add_admin
  on the parent: the node's account 1 (its super admin) is an agent there.
- Stored capabilities are written from the agent's own (caps.own), so a
  limit set by an admin above is never saved on it.
- The two-role conversion runs on every start (nothing to do once done),
  so it is not skipped when db_version passed 214 through another
  migration first._

* Fix(admins): an agent never keeps a permission its parent lost. 
  _The effective capabilities of an agent are its own, but none that an
admin above it lacks: taking a permission from a parent takes it from
its whole branch._

* Fix(admins): nodes take the new roles from their parent. 

* Fix(admins): a panel's own owner stays its Super Admin after a node sync. 

* Feat(admins): agents in the Admins page, permissions chosen on create. 
  _Two roles in the filter and the tree (Super Admin, Agent). The create
dialog is "New Agent" and opens on its permissions; the bot's Owner
label reads Super Admin in every language._

* Feat(admins): one Super Admin, everyone else an Agent. 
  _The owner is the panel's one Super Admin; every other admin is an agent
whose permissions are its capabilities. Migration 214 turns the other
super admins (every capability, room for their users) and the admin
role (its capabilities) into agents.

- Legacy admin API: the old admin mode is stored as agent, nobody
  becomes a second super admin, agents may use it within their
  capabilities.
- Clean IP scanner: for anyone allowed to change domains.
- Telegram bot: Super Admin label, the Admins menu for those allowed to
  have sub-agents, server health and node alerts for the super admin._

* Merge pull request #256. 

* Fix(admins): an old admin row shows as an agent in the tree; dead rules gone. 
  _Its tag, icon and tooltip read Agent (a node whose parent is not updated
yet still sends mode=admin), like the role filter. The tooltip's no-op
condition and the unused super_admin tag colour are removed._

* Fix(admins): the tree's crown and gold are the Super Admin's (two roles) 
  _The panel has one Super Admin (its owner) and agents: the jewelled crown
and the gold-to-rose colour now mark the super_admin role instead of a
separate is_owner flag, its tag reads the role's own label, agents keep
the person icon, and the old admin role is gone from the filter and the
icons. OwnerCrown is SuperAdminCrown; the owner text is removed._

* Fix(admin): on phones the tree pulses run slower, at the same speed on screen. 

* Fix(admin): the tree pulse shows at the start of its line, also on phones. 

* Fix(admin): on phones the tree line runs beside the usage box, not through it. 

* Fix(admin): title case for the labels on the Admins page. 
  _(cherry picked from commit 69c53f8a3c4814d7f426115bad3fbe4cac7efaad, applied to the current strings)_

* Feat(admin): living tree lines on the Admins page. 
  _Every 15 s a faint dot in an admin's colour runs down that admin's own tree
line to its sub-admins, never into other admins' lines. A sub-admin's own
dot leaves as the one from above reaches it, so the signal flows down the
tree like a nerve. The timing follows the shown rows, so collapsing or
filtering keeps the dots joined up. The dots are hidden for
prefers-reduced-motion.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
(cherry picked from commit bf4716bd02a4552dae7837875edd47cacd9f4614)_

* Feat(admin): admins as a coloured tree with a distinct owner. 
  _The admins page now draws the tree: each admin is joined to the admin above
it by a line in that admin's colour (through later siblings, an elbow into
the avatar, and down to its open sub-admins), so who is under whom reads at a
glance, also right-to-left and on phones.

- The owner (the first admin, new `is_owner` in the admins API) gets its own
  jewelled crown on a gold-to-rose avatar and an "Owner" tag in the same
  colours, unlike any other admin.
- Every other avatar shows its role (crown: super admin, shield: admin,
  person: agent) as a soft tint of the admin's own colour, like the
  panel's other icon tiles: the admins right under the root are spread over
  the colour wheel in the order they were made, outside the owner's colours;
  sub-admins take their parent's colour, slightly turned and fainter at each
  level.
- "Add admin" is now "Add Admin".

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
(cherry picked from commit 2be412d63f828e8b4d2630b2cf5ddc0d8cf97a44)_

* Merge pull request #255. 

* Fix(admins): the node page only for super admins on a parent panel. 

* Fix(admins): open each admin page by the admin's capabilities. 
  _Admins and agents saw pages in the menu that bounced them back to the
dashboard a few seconds later, or never opened:

- API: a signed-in admin whose role may not use an endpoint got a 401,
  which the admin page treats as signed out (sign in again, then the
  dashboard). It now gets a 403.
- Domains and Scanner open for whoever has "Modify domains" (agents
  too); Outbounds for whoever has "Modify outbounds", as the API
  already allowed.
- Protocols, the proxy editor (custom proxies, templates, template
  variables, base configs) and Settings: super admins only in the menu
  and the router, as the API already was.
- Scanner API: agents may use it; a scan command that saves IPs on a
  domain needs "Modify domains" (it did not check)._

* Merge pull request #281 from Hiddify-Official/fix/proxy-export-extra-fields. 
  _fix(proxy): export and import of custom proxies and base configs work_

* Fix(proxy): a custom proxy or base config bundle exported by the panel can be imported again. 
  _Exported templates carry fields (builtin_content, builtin_override, …) the import schemas refused._

* Fix(proxy): export and import of custom proxies and base configs find their bundle module. 
  _custom_proxy_bundle moved to proxy_v3/builtin_proxy_sync; the four imports still named the old place
and failed with a 500._

* Fix(proxy): exporting a saved custom proxy or base config no longer fails. 
  _The editor posts its whole form, with the fields the API returned (id, builtin, blocked_by, …);
the export schemas refused any field they did not know, so Export failed every time._

* Merge pull request #279 from Hiddify-Official/fix/settings-empty-nav. 
  _fix(settings): no empty category bar when the search matches nothing_

* Fix(settings): no empty category bar when the search matches nothing. 

* Merge pull request #278 from Hiddify-Official/fix/pwa-splash-fade-only. 
  _fix(pwa): launch screen logo fades in place, after iOS opens the app_

* Fix(pwa): the launch screen's logo fades in in place, after iOS has opened the app. 
  _It grew from 94% out of a blur over 1.2 s: its dark lower half showed before its light top, and a
page ready early faded it in while iOS was still growing the app's window out of the icon. Now it only
fades in (0.5 s), from 0.6 s after the page's start._

* Merge pull request #282 from Hiddify-Official/fix/accordion-narrow-overflow. 
  _fix(admin): accordion content fits its card on a phone_

* Fix(admin): an accordion's content no longer runs past its card on a phone. 

* Merge pull request #283 from Hiddify-Official/fix/editor-touch-scrolls-page. 
  _fix(admin): a finger dragged on a code editor scrolls the page_

* Fix(admin): a finger dragged on a code editor scrolls the page. 
  _Monaco cancels touches that start on an editor; the editors that grow to their content now keep
touches from it, so the page scrolls and a tap still places the cursor._

* Merge pull request #284 from Hiddify-Official/feat/domains-pin-sublink. 
  _feat(domains): pin sub-link-only domains and keep them on top_

* Feat(domains): a pinned domain stays put and shakes when another is dragged above it. 
  _useDragSort gets locked items: they never make room, a moved item stops right under them, and the
one it pushes against is reported (bumped) for a small shake._

* Feat(domains): sub-link-only domains show a pin, and a drag keeps them first. 
  _The server always lists sub-link-only domains first, so a domain dragged above one jumped back after
the save. They now show a pin on their number ("Always on top"), and a new order puts them first
before it is saved._

* Merge pull request #286 from Hiddify-Official/fix/openvpn-cert-missing. 
  _fix(openvpn): make the server certificate when a node has none_

* Fix(openvpn): the certificate of the child being rendered, client templates too. 
  _ensure_openvpn_certificate takes the child: the server and client
dumps make it for the child they render (a virtual child too). The
client templates get the same guard, and the migration no longer
commits in the middle of its loop._

* Fix(openvpn): make the server certificate when it is missing. 
  _Some nodes had no openvpn_certificate, so rendering hiddify-core's
OpenVPN endpoint failed on None.strip() and the whole server config dump
failed. The server config dump now makes (and saves) the certificate
when this server has none, each server its own, and the template no
longer breaks on an empty one._

* Merge pull request #287 from Hiddify-Official/feat/logs-ios-design. 
  _feat(apply): iOS Logs and Public Ports, living icons (Updated as requested)_

* Fix(admin): last review fixes for retries, downloads and the Close label. 
  _- GET retry: slow reads are retried too (a timeout cannot tell a dead
  iOS connection from a slow server), with their own time instead of
  double; the heavy ones that must not run twice say noRetry (backup
  downloads, IP-info refresh, SNI candidates, Telegram bot state, node
  problems).
- iOS app downloads: a tap on another file while one is coming starts
  it (only the same file is ignored); a file iOS will not share with its
  own type is offered as plain text / a plain file, and if nothing works
  an error shows instead of the plain download that traps the user.
- The "ready" prompt's Close is translated again (donation.close), and
  common.close is added in fa, my, pt, ru and zh, where nine places of
  the panel showed it in English.
- Both log download places show the same error, with the log's name._

* Fix(admin): every download in the installed iPhone app goes to the share sheet. 
  _The log downloads were fixed, but backups, custom-proxy bundles, QR
images (QR maker and user QR codes), the bulk-created users list, the
support box HTML and SSH files still used plain downloads, which open
iOS's preview inside the installed app with no way back.

All of them now go through shared/utils/save-file.ts (saveBlob for files
made in the page, saveUrl for server files): in the installed iOS app
the file goes to the share sheet, elsewhere it downloads as before. The
"ready" prompt is mounted once for the whole panel (FileReadyHost in
App.vue) instead of in each page; useFileSave and FileReadyDialog are
replaced by it._

* Fix(admin): review fixes for downloads, retries and the no-connection state. 
  _- iOS app download: a file that does not come shows an error instead of
  falling back to the plain download (which trapped the user in iOS's
  preview); no fetch at all without a share sheet; a second tap while
  the file is coming is ignored, and the viewer's button shows it busy.
- GET retry: not after a slow read ran out its own long timeout (node
  checks, specs, backups would wait minutes for the same error); the
  noRetry option is declared for callers.
- No Connection keeps showing (busy) while Try Again reads again,
  instead of blinking away.
- useFileSave reuses isStandalone / isIos from usePwaInstall;
  FileReadyDialog uses formatBytes; the log label is computed once.
- The commander shortens only update-wg-usage's output in the log;
  other commands keep their whole output._

* Feat(admin): a clear "No Connection" state when the server gives no answer. 
  _The log viewer showed a red box with axios's raw text. When a read gets
no answer at all (even after the retry) it now shows an iOS-style empty
state: a vector Wi-Fi glyph with an orange slash whose waves try to
reach out, "No Connection", a plain line saying the internet may be off
or weak, and a Try Again capsule. It retries by itself when the device
comes back online. New lines common.noAnswerTitle and common.retry in
all 28 languages; common.noAnswer reworded to match._

* Fix(panel): keep the commander's output out of the log, but its start. 
  _update-wg-usage runs every minute and its whole output (every WireGuard
peer's key and counters) went into hiddify_panel.err.log, growing it by
megabytes a day (25 MB on a test server) and keeping the keys in it.
The log now gets the first 200 characters and the length._

* Fix(admin): a read that gets no answer is sent once more, and says so plainly. 
  _Opening a log showed "timeout of 8000ms exceeded": the server answers in
~75 ms, but on an iPhone an installed app back from the background keeps
its dead connection (the first request hangs until its timeout), and
mobile networks drop requests now and then.

- A GET with no answer at all (timeout, network error) is retried once
  with more time (at least 15 s).
- An error with no answer reads "No answer from the server. Check your
  connection and tap Refresh." (common.noAnswer, all 28 languages)
  instead of axios's raw text.
- The log viewer reads the log again by itself when the app comes back
  to the front with the log still failed._

* Feat(apply): the wide Logs list fills down the first column, then the next. 
  _On wide screens the two-column list read row by row (left, right, next
row), zig-zagging through the newest logs. CSS columns now fill the
first column top to bottom, then the next._

* Fix(apply): log downloads in the installed iPhone app go to the share sheet. 
  _In a home-screen web app on iOS a plain download opened the file
preview inside the app, with no back or close button. A new window does
not help (the Safari sheet has no session cookie: 401). The file is now
fetched in the app and handed to the iOS share sheet (Save to Files,
Telegram...); when the fetch took too long for iOS, a small "ready"
prompt opens the sheet with one more tap. Elsewhere downloads are as
before._

* Fix(apply): log messages use the readable name, not the file name. 
  _"WARP (Errors) sent to your Telegram" instead of "warp.err.log sent...";
the same in the clear-one confirmation and the list of logs that could
not be cleared (logLabel in api.ts)._

* Fix(admin): review fixes for the Apply page and dialogs. 
  _- A maximized dialog takes the padded mask's height (not 100vh), and
  bottom sheets do not get the home-bar space twice.
- Live tiles: only CSS animations are wound down (never the tile's own
  transitions), and coming back restarts the ones that already ended.
- The phone log menu: another row's menu opens at that row, and Send to
  Telegram is disabled while that log is being sent.
- Each log row's name and look are worked out once per list.
- Service names other than acronyms are capitalized again.
- The log viewer is labelled by its title (aria-labelledby)._

* Fix(admin): a wider Public Ports dialog, so service names stay on one line. 
  _40rem was only 560px with the panel's 14px root font: in landscape and on
desktop names like "Hysteria 2 QUIC HC" wrapped. 54rem (~756px), still
shrinking to the screen on narrower ones._

* Fix(admin): dialogs stay below the iOS status bar band in the installed app. 
  _iOS blurs a band under the status bar of a standalone web app; a tall
dialog reached up into it, so its title and close button came out
blurred. The dialog mask now keeps the safe areas free._

* Fix(admin): sharp text and whole service names in Public Ports. 
  _Drop the glass-in-glass backdrop filters (Safari, above all in the
installed PWA, drew the text inside them blurry), let long service
names wrap instead of being cut, and keep the row hover to real mice._

* Fix(admin): a tap no longer leaves a neighbouring live tile running. 
  _After a touch, Safari sends a made-up mouse hover, often onto a
neighbouring tile, which then stayed alive. Mouse hovers within a second
of a touch are ignored._

* Feat(admin): living port glyphs; shared live-tile behaviour. 
  _Each Public Ports tile now comes alive on hover (mouse) or a tap (touch):
the globe turns, the lock opens, the bolt flashes, the waves flow...
The hover/tap/smooth-stop logic moves from LogTile into the
useLiveTile composable so both tiles share it._

* Feat(admin): iOS-style Public Ports dialog with vector service tiles. 
  _A gradient hero with a vector shield and TCP/UDP counts, Liquid Glass
grouped lists, Settings-like glyph tiles per service, readable names
and port capsules that copy on tap._

* Fix(apply): the three tools in one row on phones. 
  _Reset Cache, Public Ports and Live Connection Test wrapped onto two
lines on a phone (each button as wide as its label). On narrow screens
they are now three equal tiles in one row, icon over a label that may
take two centred lines. Wide screens unchanged._

* Feat(apply): long log lines wrap under themselves in the log viewer. 
  _The terminal view showed the log as one flow of text, so on a phone the
wrapped part of a long line started at the left edge like a new line
(status.log, tracebacks, Redis lines...). Each log line is now its own
block with a hanging indent: its continuation sits under it, indented,
and a faint rule shows where each line starts. No change with wrapping
off. The live run output uses the same view._

* Feat(apply): the log viewer titled by the log's readable name. 
  _The viewer's header shows the readable name (Status, Redis Server, ...)
with the exact file name small under it, as the list does._

* Fix(apply): the log icons come alive on a tap in iOS Safari. 
  _iOS Safari does not tell a click came from a finger and sends no click
for a plain span: the tap is now told by the pointerdown's own type and
played on pointerup, on a pointer-cursor tile (touch-action manipulation,
no text selection). With Reduce Motion a tap still answers, with a soft
fade of the glyph instead of no motion at all._

* Feat(apply): living vector icons for the logs. 
  _Each log tile is a vector glyph (LogTile.vue) whose parts move while it
is alive: the core's gear turns, the status heart beats (lub-dub), the
update arrow drops from its cloud, the power ring turns, the install box
hops and lands, the Redis layers light up one after another, the users
bob, the server lights blink, the WARP cloud glides past speed lines,
the calendar's days get ticked, other pages get their lines written.
A mouse brings a tile alive while over it; a tap (touch) plays it for
about two cycles. Stopping lets the running cycle finish (Web
Animations), so it always comes to rest smoothly; the tile lifts and
glows in its colour while alive. Off with prefers-reduced-motion._

* Feat(apply): logs listed by a readable name. 
  _"redis-server.log" shows as Redis Server, "0-install.log" as Install,
"status.log" as Status (known logs by name, others tidied: separators to
spaces, title case, known acronyms upper case). The errors and output
parts of a pair (name.err.log / name.out.log) get a small Errors /
Output capsule. The file name stays as the row's tooltip and in the
log viewer._

* Feat(apply): the Logs list in an iOS style. 
  _An inset grouped list like the iOS Settings app: each log gets a
coloured tile with a white glyph by what it is (red for an error log,
blue for the panel, green for updates, ...), hairline separators under
the text, a soft press highlight, empty logs dimmed and big ones (10 MB
or more) sized in orange. The header has a Console-like dark icon, a
large title, a count/size summary, a red capsule Clear All and a round
refresh that spins while it loads. Wide screens keep the actions as
tinted circles; phones get one ⋯ that opens them in a frosted menu.
System colours for light and dark mode._

* Merge pull request #267 from Hiddify-Official/fix/user-form-enable-pill-rtl. 
  _fix(admin): the Enabled pill of the user form fits its switch in RTL_

* Fix(admin): the Enabled pill of the user form fits its switch in RTL. 
  _The pill's padding was physical (tight on the right, where the switch sits
in English). In Persian the switch moves to the left and got the wide side,
so the pill's rounded end no longer wrapped it and the switch looked like it
stuck out of the green pill. Logical padding keeps the tight side on the
switch in both directions._

* Merge pull request #268 from Hiddify-Official/fix/ios-input-zoom. 
  _fix(admin): no iOS auto-zoom on form fields in a browser tab_

* Fix(admin): no iOS auto-zoom on form fields in a browser tab. 
  _iOS Safari zooms the page into any focused field under 16px (the admin
fields are 14px) and keeps it zoomed after the keyboard closes, so a dialog
(for example the domain's gateway ports on a phone) looked cut off on the
right. maximum-scale=1 was set only in the installed app; it is now set on
iOS in a browser tab too (iOS still allows pinch zoom). Android is left as
it is: there it would block pinch zoom, and Android does not auto-zoom._

* Merge pull request #269 from Hiddify-Official/feat/pwa-splash. 
  _feat(pwa): launch screens with the embossed Hiddify logo_

* Feat(pwa): the manifest's background color is the launch screen's light blue. 
  _Android and desktop Chrome paint the installed app's window in it, with the
icon, before the page loads; it was near black, so the light launch screen
came after a dark flash._

* Feat(pwa): the launch screen's logo takes the color chosen for the app icon. 
  _When a color was chosen for the installed app's icon (App Color), the
launch screen's logo now shows in it, as the icon on the home screen: the
admin hexagon's ring and logo, the user tile, their shadows and glow, in
shades of that color. The colors are CSS variables whose fallbacks are the
stock blue, so with no color chosen the screen is unchanged (pixel for
pixel); the vector drawing is the same._

* Feat(pwa): the user tile has a soft shadow around it and a bevel. 
  _A shadow hugging the tile (its outline 20 times, a little bigger and lower
each time, each very faint: soft, all vector) and a bevel inside (a lit
top edge, a darker bottom edge), so the tile stands out. The tile keeps
its size; its box grows to hold the shadow._

* Feat(pwa): the user page's launch screen shows its blue tile icon, the same way. 
  _Built like the admin one: the user app icon's blue glass tile with the
white logo, drawn in SVG (sharp, no filters), embossed (lit edges and top
on the glass, a lit rim and a shadow on the logo), a blue glow behind it
and a shadow on the surface it stands on, on the light blue background._

* Feat(pwa): the admin launch screen shows the Hiddify Manager hexagon, embossed. 
  _The admin panel's installed app now opens on its top bar's hexagon logo
(blue ring, white glass, blue logo) drawn in SVG so it shows at once,
embossed: a lit top on the glass, a bevel and shadow on the logo, a soft
blue shadow under the hexagon. "Hiddify Manager" fades in under it, on a
light blue background (deep navy in dark mode). The user page keeps its
plain blue logo._

* Feat(pwa): a launch screen with the Hiddify logo fading in. 
  _The installed app (admin and user) showed a white page until the app's
script had loaded. Now the Hiddify logo fades in slowly in the middle
(faint to full, a little blur and scale) and the screen fades out once the
app has drawn into its root element (at least 1.5 s, at most 15 s). Admin:
slate logo, dark background in dark mode; user: blue logo. Browser tabs are
unchanged._

* Merge pull request #270 from Hiddify-Official/fix/share-sheet-icon. 
  _fix(pwa): full-size icon in the iOS share sheet header_

* Fix(pwa): full-size icon in the iOS share sheet header. 
  _iOS takes the largest icon a page names for the share sheet header. That was
the 256 px tab icon, a tile with see-through corners, which iOS draws small
on a white plate. A 512 px apple-touch-icon (a full square, the same picture
as apple-180, also in the App Color colors) is now the largest, so the header
shows the icon full size. The home screen keeps apple-180 (its exact size),
the tab keeps its icon._

* Merge pull request #272 from Hiddify-Official/fix/tile-tip-below-topbar. 
  _fix(admin): tooltips open below their element when the top bar is in the way_

* Fix(admin): every tooltip opens below its element when the top bar is in the way. 
  _The tile cards were one case: `v-tooltip.top` is used in about 100 places,
and any element just under the fixed top bar (after the page has scrolled)
got its tooltip under the bar. One page-wide observer now moves such a
tooltip below its element as it is added, before it is drawn, the way
PrimeVue does at the screen's edge. The tile-only code goes._

* Fix(dashboard): tile cards open below the tile when the top bar is in the way. 
  _A tile's card opens above it, and PrimeVue only moves it below when it would
leave the screen. For the first row of tiles it went under the fixed top bar
instead, blurred by the bar's glass and cut off. Once the card is shown, if
it reaches under the top bar it moves below the tile (with its arrow), as
PrimeVue does at the screen's edge._

* Merge pull request #274 from Hiddify-Official/fix/admin-form-sticky-actions. 
  _fix(admin): dialog buttons in a sticky row at the bottom, as in the user form_

* Fix(admin): every dialog's buttons in a sticky row, as in the user form. 
  _The domain dialog's change, for the other dialogs that had their buttons in
the dialog's footer (a strip joined to the dialog's bottom edge): account
password and configs, user page, apply confirm, broadcast, subscription
node, parent enable, add client, disable dead configs, domain IPs,
certificate progress, free test, WARP terms, HTML preview and template
gallery, SSH host key and link, users guide, add limits, add domain, bundle
export, donation, legacy actions, template create and view. The row is the
last thing in the dialog's content, stuck to its bottom, with the content
showing under it. Left as they are: chart card footers (not dialogs), the
full-screen HTML editor, log and SSH file viewers and the command box._

* Fix(domains): the domain dialog's buttons in a sticky row, as in the user form. 
  _They were in the dialog's footer, a strip joined to the dialog's bottom
edge. Now they are the last row of the form, stuck to the bottom like the
user form's, with the form showing under them._

* Fix(users): bulk create keeps Cancel / Create in one sticky row on a phone. 
  _The result step (download, copy, done) is not a form: it stays stacked and
is not sticky._

* Fix(admin): the other form dialogs keep their buttons at the bottom too. 
  _The same as the admin form, for the form dialogs whose Cancel / Save row
was only at the end of the content: My configs, Add node, Outbound, the Add
domain wizard (each step) and bulk create users. A shared `.dialog-actions`
class (_utils.scss) makes the row stick to the bottom of the dialog._

* Fix(admins): Reset Password out of the sticky button row. 
  _On a phone it took a whole row, so the always-visible bar was two rows
high. It now sits just above the bar, in the form; the bar keeps Cancel
and Save in one row._

* Fix(admins): Save and Cancel always at the bottom of the admin form. 
  _With Advanced open the admin form is longer than the screen, and its
buttons were only at the end of it. The button row now sticks to the
bottom of the dialog, as in the user form, and the form scrolls under it._

* Merge pull request #275 from Hiddify-Official/fix/chart-pick-column. 
  _fix(dashboard): a tapped column stays picked in the trend charts_

* Fix(dashboard): a finger scrolling the page over a chart does not open its tooltip card. 

* Fix(dashboard): keep a tapped chart card also through the compatibility mouseout. 
  _After a tap Chromium also sends a compatibility mouseout (a MouseEvent, no
pointer type). The plugin now goes by the last pointer used on the page: while
a finger or a pen is in use, a leave does not close the card._

* Fix(dashboard): a tapped column stays picked in the trend charts. 
  _On a phone a tap did not pick a column in the usage and users trend cards:
- Weekday and calendar views: a tap sends mouseenter and click together; the
  mouseenter picked the column and the click toggled it off again. Now a mouse
  picks on hover, a tap picks and keeps it (usePick). The weekday view also
  draws the picked column (and its day) in full color, not only the busiest.
- Bar and line views: a lifted finger sends a pointer "leave", which Chart.js
  took for the mouse leaving, so the tapped column's card closed at once. That
  leave is now ignored for a finger or a pen (a tap elsewhere or a scroll still
  closes it)._

* Merge pull request #276 from Hiddify-Official/fix/chart-tip-inside. 
  _fix(dashboard): chart tooltips stay in the chart, below the top bar_

* Fix(dashboard): a closed tooltip card of a live chart stays closed when its data refreshes. 

* Fix(dashboard): a scroll closes a live chart's tooltip card also after the chart was made again. 

* Fix(dashboard): a tooltip of a point hidden under the top bar opens just below the bar. 

* Fix(dashboard): a chart's tooltip card opens on the part of the chart that is seen, not under the top bar. 

* Fix(dashboard): a chart's tooltip card stays inside the chart. 
  _With no room above the point the card went below it without checking the
room there: a tall card (the 7-day average and one row per node) for a point
halfway up ran past the chart and the dashboard card cut its last rows off.
When it fits neither above nor below, the card now goes beside the point
(after it in the reading direction when there is room, else before it), kept
inside the chart's height._

* Merge pull request #277 from Hiddify-Official/fix/dashboard-tile-overflow. 
  _fix(dashboard): tile and card texts fit narrow screens_

* Fix(dashboard): long footer labels and user modes wrap inside their card. 

* Fix(dashboard): tile texts fit narrow tiles instead of running out or being cut. 
  _On a narrow phone (an iPhone with Display Zoom is 320 px wide), in Persian
(its digits) or a long language, a tile's trend chip ("-42.8% last day vs
average") ran past the tile's edge, and its name, period, ring caption and
compare labels were cut off with an ellipsis. The chip is now never wider
than the tile (its label goes to a second line, the arrow and the number
stay together), and those texts wrap instead of being cut._

* Merge pull request #253 from Hiddify-Official/feat/telegram-bot-advanced. 
  _feat(tgbot): Advanced mode for the Telegram bot_

* Feat(telegram-bot): animated emoji everywhere with the animated icons on. 
  _With the Animated Icons option on (the bot's owner has Telegram
Premium), not only the classic inline buttons get their emoji animated:
- the rich buttons (most of the bot's screens) carry their icon inside
  the pill (before, their emoji was taken off and no icon shown);
- every emoji in a message's text and captions is a custom emoji, the
  plain emoji inside, so a chat without Premium loses nothing (Telegram
  shows the plain one); at most 50 per message, none inside code;
- the keys by the message box get their icon too, and are still known
  by their text without the emoji; the keyboard is sent again when the
  icons turn on or off.
More custom emoji sets (status dots, clipboard, calendar, siren) and
close emoji for the ones no set has (envelope, unlocked lock, agent…)._

* Feat(telegram-bot): translations of the lock without a page text. 

* Fix(telegram-bot): third final review fixes. 
  _- The QR scan and emoji status keys work again from the same message
  (their screen is not redrawn after a use); the lock stays one-time.
- Deleted users (a delete keeps the row) leave the subscribers group too,
  unless the same person has another active account.
- An agent's bot deleted in BotFather is forgotten (the agent can make a
  new one), not called every few minutes.
- A backup download key works for a minute from its first use (a
  browser may ask twice, the screen's keys share it), then nothing.
- When Telegram refuses the backup's keys, the retry drops only the IP
  ones, not every link.
- A locked action waits when the fingerprint page cannot open (no panel
  domain), instead of going through without it.
- More days count against the active-user limit only for ended
  packages, more data only for users out of data.
- Update Panel keeps its watch before asking every server, so a panel
  restarting for its own update still tells when it is done.
- The config file's host check reads IPv6 addresses right._

* Feat(telegram-bot): translations of the admin's own limit text. 

* Fix(telegram-bot): second final review fixes. 
  _- An admin's card and a new agent never get more users than the admin's
  own limit, as the panel's Admins page (owner and super admins: none).
- A confirm, an unlock and a download key are read and deleted in one
  step (MULTI/EXEC): two presses at the same moment cannot both pass.
- Doing something (a bulk action, a change on an admin's card, Apply,
  the config test, turning a lock on or off) is not a Back step: Back
  shows the screen it was done from, never its confirm again.
- A usage reset that turns a user out of data on again counts against
  the active-user limit, in bulk and on one user's card.
- Opening the admin link again forgets only the phone's lock key: the
  locks stay, and the next one asks the biometrics to keep a new key.
- The key that makes an agent's bot acts as a Cancel keyboard, and the
  menu keyboard comes back with the "ready" message.
- The agents' bots are pointed here again only when the panel's address
  changed (or from the Telegram Bot page), not every few minutes.
- Send Message finds an admin whose name is all digits._

* Fix(telegram-bot): Ending Soon in the admin's home summary, as its filter button. 

* Fix(telegram-bot): Title Case on the English buttons. 
  _Every English button label starts each word with a capital (Morning
Report, Biometric Lock, Bulk Actions, Config Test, My Own Bot, Set Up
the Open Button…); short words inside (the, of, to, an…) stay small,
proper names (sing-box, iPhone) as they are. The Mini App's Scan Again
gets its icon._

* Feat(telegram-bot): an icon on every button. 
  _The buttons that had only a word (Admins, Bulk actions, Apply, Config
test, Nodes, Domains, Biometric lock, Morning report, The Bot's Open
Button, My own bot, My Account, Update Panel, Open in the panel, the
config file formats…) get the icon of the screen they open, so every
key reads at a glance. The icons are in the code, the same in every
language; the screen titles keep theirs._

* Feat(telegram-bot): translations of the lock key and expired confirm texts. 

* Fix(telegram-bot): final review fixes. 
  _- Biometric lock: changing a lock asks the biometrics too, and an unlock
  needs the key kept in the phone's biometric storage (Telegram gives it
  back only after the fingerprint/face; the server keeps its sha256), so a
  page that only says "ok" no longer unlocks. The first confirmation puts
  the key there; opening the admin link from the panel again starts the
  locks over (a new phone).
- Bulk actions run only on the users their confirm screen showed: a press
  without one (pressed twice, an old confirm) does nothing.
- An agent's own bot keeps its keyboard and live card apart from the
  panel's bot; the agents' bots are pointed here again with the panel's
  webhook (a new domain or admin path); Update Panel is for the panel's
  bot only.
- Backup download keys without GETDEL (Redis 6.0 on Ubuntu 22.04).
- The subscribers group check is paced under Telegram's limit; the admins
  list counts users in the database; a real IP check for config files._

* Feat(telegram-bot): Update Panel for the panel's owner only. 
  _Only the owner sees the Update Panel key and may use it; the other super
admins keep Apply, the config test and the scanner._

* I18n(telegram-bot): refresh outdated translations (reply prompt, welcome) and the new texts. 

* Fix(telegram-bot): review fixes for the latest bot features. 
  _- Send Message: picking a user clears what the admins' flow left (a
  message for one user could go to every admin); the admins' flow steps
  keep the writing like the users' ones.
- Backup download keys are used once and last 15 minutes (a forwarded or
  logged link gives nothing); Backup History pages hold 20 backups (each
  takes 3 of the 100 formatted parts a message may hold); the server's IPv4
  is offered (red, over https) when no domain is it; the retry without
  plain-http links drops only those.
- Update Panel: the waiting is a message of its own (it no longer rewrites
  the screen the admin is on), the server list is kept two minutes, and a
  node is updated with the key of the admin who pressed it.
- A backup link opened by someone who is not the owner says so (it showed
  "linked")._

* Feat(telegram-bot): the Server Status key is now "Action & Status" 
  _The admin keyboard's key holds the operations too now, so it reads
"📊 Action & Status" (in all bot languages). Its old label in every language
still opens the screen (a chat may keep the older keyboard), and the
keyboard version is raised so every admin's keyboard is sent again._

* I18n(telegram-bot): Update Panel texts in all 26 bot languages. 

* Feat(telegram-bot): Update Panel for this server and each node. 
  _With Advanced on, super admins get "Update Panel" on the status screen: the
servers as keys, green the ones answering and red the others. A green one
asks first (several minutes, the panel restarts), then runs the panel's
own update: this server's Apply action, or the node's, called with the
owner's own key (the admins are the same on the parent and its nodes). The
message waits ("Updating…", minutes so far) and says how it ended. The
panel restarts during its own update, so a scheduled job (every minute,
one worker) watches the updates kept in redis, also after the restart._

* I18n(telegram-bot): the Free Test stats texts in all 26 bot languages. 

* Feat(telegram-bot): Free Test stats (got it, using it, not connected yet, ended) 
  _A Stats key on the admin's Free Test screen counts the people this admin's
free test went to and where each test account stands now: using it (and
online now), not connected yet (never connected, nothing used), and ended
(days or data used up, turned off, or deleted)._

* I18n(telegram-bot): the Free Test screen texts in all 26 bot languages. 

* Feat(telegram-bot): a clearer Free Test screen with Copy and Share keys. 
  _The admin's Free Test screen now says its state (on/off), then "What they
get" (days and data), "How it is given" (automatic or with approval) and
"Your invite link" with one line on what to do with it. The link is a
tap-to-copy code, and two keys: Copy Link (copies it) and Share Link
(Telegram's share window with the link and a short text)._

* I18n(telegram-bot): Send Message to admins in all 26 bot languages. 

* Feat(telegram-bot): Send Message to admins too (all of them, or one) 
  _Send Message first asks who it is for: "To Users" keeps the two keys it had
(all users, one user), and "To Admins" offers the same for the admins under
this one: all of them, or one found by name, Telegram ID or @username.
Only admins under the sender, never the sender.

Back now goes one choice at a time in Send Message and Backup: a screen
whose first argument differs is a step further (it used to take the last
step's place when it had as many arguments)._

* Feat(telegram-bot): the whole month of backups on pages in Backup History. 
  _A message holds about 40 backups: the older ones of the last 30 days are
on further pages (« 1/3 »), each name still a link to download it._

* I18n(telegram-bot): the backup history texts in all 26 bot languages. 

* Feat(telegram-bot): download any backup of the last month from its domain or IP. 
  _Backup History lists the last 30 days only. Each backup's name is a link
(/start bk_<name>) that opens it in the bot: a key per domain or IP (green
with a valid certificate, red without), each a link to
api/v1/tgbot/backup/<key>/ where a random key, made for the owner and
kept an hour, gives that one file. Behind the biometric lock for backups
when it is set._

* Fix(telegram-bot): a toast without text no longer crashes the screen. 
  _Ctx.toast(None) (the Open button's guide passes None when there is nothing
to say) failed on None[:200], so pressing "Set up the Open button" showed
the generic error. Found by the bot crawl._

* I18n(telegram-bot): the backup menu texts in all 26 bot languages. 

* Feat(telegram-bot): Backup Now and Backup History in the admin's Settings. 
  _The Backup key now asks: "Backup Now" takes one (as before, behind the
biometric lock when set) and "Backup History" lists the backups kept on the
server, newest first, in a box that opens: closed, it shows the newest one
only (each backup takes two lines). Taking a backup is not a Back step._

* Feat(telegram-bot): no plain-http links in the backup message. 
  _The backup message offers the panel over https only: no plain-http key for
the server's IP, and domains without a valid certificate keep their red
"Not Secure" key over https (the browser warns). The admin link holds the
sign-in key and is never sent in cleartext._

* Feat(telegram-bot): the server's IP over plain http next to its secure key. 
  _The backup message always offers the server's IPv4 over plain http (red
"⚠️ Not Secure IPv4"), also when the IP has a valid certificate and its
green "🔒 Secure IPv4" key: some networks only let http through. Domains
stay one key each._

* Feat(telegram-bot): backup links secure by the panel's certificate check. 
  _A link is "Secure" (green) when the panel holds a valid certificate for its
domain (tls_status "valid"), "Secure" through a CDN (green), and "Not
Secure" (red) when it has none a browser trusts (missing, self-signed,
expired), plus the server's bare IPv4 over plain http. Replaces the extra
plain-http key per domain._

* Feat(telegram-bot): a red "Not Secure" key for each own domain too. 
  _The backup message now also offers plain http to each of the server's own
domains (red "⚠️ Not Secure", after the secure and CDN keys), not only to
its IPv4 ("⚠️ Not Secure IPv4"). Up to 20 keys._

* Feat(telegram-bot): backup links say how they open, not the address. 
  _The backup message's link keys no longer show the panel's IP or domain
(the message may be forwarded or shown): "🔒 Secure IPv4" / "🔒 Secure" for
the server's own address or domain, "🔐 Secure" through a CDN (all green),
and "⚠️ Not Secure IPv4" / "⚠️ Not Secure" for plain http (red)._

* I18n(telegram-bot): the Open button texts in all 26 bot languages. 

* Feat(telegram-bot): tell the owner when the bot's Open button is missing. 
  _Telegram sets the bot's "Open" button (its Main Mini App) only from
@BotFather, so a panel started on a new server has none and the steps sat
deep in Settings. The bot now asks Telegram (getMe's has_main_web_app,
kept for a day when set and five minutes when not): while it is missing
the owner's home screen says so, with a screen of the steps, the exact link
to copy for @BotFather and a "Check again" key; Settings shows its state._

* Fix(telegram-bot): second review fixes for Advanced mode. 
  _- Bulk actions: every user they can turn on (on, renew, more days or data
  for an ended package) counts against the active-user limit; the confirmed
  users are kept in a short-lived key of their own (read once); the list and
  bulk actions share one filter rule (accounts.narrowed).
- Subscribers group: the daily check goes round the users (a cursor), reads
  them in batches and reaches newly ended users too.
- Mini App: a token is used only after Telegram's signature checks out (a
  forged answer no longer burns it), an agent bot's token needs its switch,
  a reused token gets its full ten minutes again and follows the language.
- The bot's resources answer 403/404/415 themselves (no 500 from abort)._

* Fix(telegram-bot): review fixes for Advanced mode. 
  _- A new agent made in the bot starts with no capability (never one its
  creator lacks), as on the panel's Admins page.
- Bulk renew keeps the active-user limit, the database narrows a bulk's
  users first, and the action changes exactly the users the confirm showed.
- A super admin is managed by super admins only (as the panel).
- An agent's bot: its Mini App pages and panel sign-in are checked with that
  bot's token and answered from it; it uses no animated icons or topics
  (their state is the panel bot's).
- The subscribers group: groups only (a channel post has no sender to
  check); the daily check counts every linked user before its cap.
- Keys drawn again and again reuse one Mini App token while it is unused.
- The bot's own resources answer 404 themselves (no 500 from abort)._

* Fix(telegram-bot): an agent bot's webhook answers 404/403 itself. 

* I18n(telegram-bot): Advanced mode texts in all 26 bot languages. 

* Feat(telegram-bot): Advanced subscribers group (only active users in it) 
  _With Advanced and its subscribers-group switch on, the owner makes the bot
an admin of a group, turns on join approval and sends /guard there. Join
requests are approved for Telegram accounts linked to an active user or an
admin and declined (with how to link) for others; active users get a key
to join (an invite link that asks to join); every day the users whose
package ended leave the group (free to ask again after renewing)._

* Feat(telegram-bot): Advanced reseller bots (Telegram managed bots) 
  _With Advanced and its reseller-bots switch on, an agent presses "My own
bot" in Settings; Telegram asks them to create a bot and hands it to the
panel's bot (managed bots, Bot API 9.6). The panel takes its token, points
its webhook to api/v1/tgbot/m/<bot id>/ and runs the same bot code there:
during an update of an agent's bot the panel's bot object uses that bot's
token and username (a context variable, kept in background sends too), the
bot knows only the agent and their own users, and the chat state is kept
apart per bot. The config file now fetches each format as its app.

Needs "Bot Management Mode" on for the panel's bot in @BotFather._

* Feat(telegram-bot): Advanced Mini App features: biometric lock, QR scan, emoji status, config file, haptics. 
  _A small Mini App page of the bot (api/v1/tgbot/app/act/) does what only a
Mini App can, each time with a one-time token for that chat and the result
signed by Telegram:
- Biometric lock: each admin picks in Settings which actions (delete a
  user, bulk actions, Apply, backup, changing an admin) need their
  fingerprint or face first; after it the bot sends the key again and that
  one press goes through.
- QR scan: an admin scans a user's QR code and gets that user's card (only
  their own users).
- Emoji status: a user puts Hiddify's icon by their name until the package
  ends (Telegram Premium).
Users can also get their configs as a file (sing-box, Clash, links), and
the admin panel opened from the bot taps the phone on every button._

* Feat(telegram-bot): Advanced Apply, config test and clean IP scanner. 
  _With Advanced on, super admins get three keys on the status screen: Apply
(a confirm step, then the bot says when it is over and whether it
finished), Config test (the last config health result per app, a new test
on request, its result sent when ready) and the clean IP scanner, which
opens the panel's scanner page as a Mini App (the scan runs from the
admin's own internet). The Mini App sign-in takes a page to open, only
from a fixed list._

* Feat(telegram-bot): Advanced bulk actions and admins in the bot. 
  _With Advanced on, the users list gets Bulk (one action on all users of a
tab: days, data, renew, reset, on, off, delete; a confirm step with the
count and names; turning on stops at the admin's active limit and the panel
keeps its last user) and Admins (the sub-admins and agents under the admin,
a card per person to turn them off or on, raise their user limits and copy
their panel link, and a new agent when the admin may add sub-admins)._

* Merge pull request #254 from Hiddify-Official/feat/liquid-glass-material. 
  _feat(admin): Liquid Glass as one material on every surface_

* Fix(admin): Liquid Glass secondary text keeps its contrast on clear glass. 

* Perf(admin): a smaller Liquid Glass blur on phones. 

* Feat(admin): Liquid Glass as one material on every surface, a stronger glass strength. 
  _The page's own cards (dashboard, apply, backup, nodes, protocols, settings, users, ssh, telegram bot, inbox, domains,
outbounds, my account) painted the content color without a blur, so they only paled as the glass grew. They now share
the material of the side menu: a fill, the page blurred, saturated and lit behind it, a lit top rim and edge, a glow
inside the edges, a specular band and a depth shadow, all derived from the strength. A surface inside a surface is a
lighter layer without a second blur. The background's waves get livelier with more glass, floating windows and bars
follow the strength too, and the system's reduce-transparency setting gives the solid end._

* Merge pull request #258 from Hiddify-Official/fix/admin-legacy-api-holes. 
  _fix(admins): close privilege holes in the legacy admin and user API_

* Fix(admins): close privilege holes in the legacy admin and user API. 
  _The legacy endpoints (/admin_user/, /user/) missed checks the Admins
and Users pages have:

- An admin read its parent's UUID (parent_admin_uuid), which is the
  parent's API key: an admin right under the owner could act as the
  owner. A parent outside the caller's own subtree is no longer shown.
- An admin could raise its own limits and reset its own usage
  (PATCH /admin_user/<own uuid>/), and give a sub-admin limits above
  its own. Own limits and usage are now locked; a sub-admin's limits
  stay within the caller's.
- default_outbound_slug (admins) and preferred_outbound_slug (users)
  now need "Override preferred outbound", as on the pages._

* Merge pull request #259 from Hiddify-Official/fix/server-stats-super-only. 
  _fix(dashboard): server-wide stats for super admins only_

* Fix(dashboard): server-wide stats for super admins only. 
  _Admins and agents saw the server's CPU, memory, top processes, the
nodes with their addresses, the disk detail and the server's public
ports. They are resellers of users, not operators of the servers: they
now see only their own users' usage.

- Dashboard API: system, processes and node stats only for the super
  admin and peer nodes; the disk detail likewise.
- Server status API: no system stats for admins and agents.
- /all-public-port/: super admin only (used by the Apply page only).
- Dashboard: the server health card and its live feed only for super
  admins._

* Merge pull request #261 from Hiddify-Official/fix/backup-summary-counts. 
  _fix(backup): right counts, each in its own colour_

* Feat(backup): each count in its own colour, with a coloured icon. 
  _Users blue, admins violet, domains green, custom proxies amber, nodes
pink: a lightly tinted tile, the icon in a badge of its colour, and the
label in a darker shade of it on the light page (mixed with the text
colour on the dark page), so every label stays above 4.5:1._

* Fix(backup): count what the backup holds as the panel shows it. 
  _The Backup page's counts were raw table sizes:
- users counted the deleted ones too (90 instead of 34),
- domains counted every node's domains (18 instead of this panel's 7),
- custom proxies counted all the built-ins (118), while the file holds
  only yours and the built-ins you changed (5).

Both the page (current_summary) and the preview of a file to restore
(summarize) now count users that are not deleted, this panel's own
domains, and the custom proxies the file really holds._

* Merge pull request #262 from Hiddify-Official/feat/login-hexagon-logo. 
  _feat(login): the admin sign-in shows the panel's hexagon logo_

* Feat(login): the admin sign-in shows the panel's hexagon logo, as a vector. 
  _The sign-in page still showed the old logo (a white PNG on a gradient
square). It now shows the hexagon logo of the admin panel's top bar,
drawn as inline SVG: a ring in the primary colour, a white glass tile
(SVG gradients instead of the top bar's glass picture) and the Hiddify
mark on it. The unused logo_url is gone._

* Merge pull request #263 from Hiddify-Official/feat/server-specs-tab. 
  _feat(dashboard): Server tab with full server specs in the IP sheet_

* Feat(dashboard): a processor icon with its maker's logo on the Server tab. 
  _The processor card's icon is now a CPU seen from above (vector): the
dark package with its pin-1 mark, the silver heat spreader with side
lugs and tabs, and the maker's current logo (Simple Icons) printed in
the middle at the size of a real lid, without a product-line name. A
metal gleam passes over it now and then._

* Feat(dashboard): the CPU maker's vector logo and colour on the Server tab. 
  _The processor card shows its maker's logo from Simple Icons (AMD,
Intel, Arm, Qualcomm, NVIDIA, Apple) white on the maker's colour, with
a light gleam passing over it now and then: AMD green, Intel's logo
blue, Arm red. Other makers keep the live chip icon._

* Feat(dashboard): Server tab with the server's full specs in the IP sheet. 
  _Next to IPv4 / IPv6, a Server segment shows everything the server can
tell about itself: the processor (model, maker, micro-architecture and
generation from its name or family/model, base/max/current clock,
sockets, cores, threads, caches, instruction sets such as AES-NI and
AVX, hypervisor, open CPU flaws), memory, disks, root file system, the
system (OS, kernel, virtualisation, hardware maker, BIOS) and the
network (cards, congestion control, kernel limits), with live load,
memory use and uptime.

Read without root from /proc, /sys, lscpu and lsblk
(hutils/server_specs.py), this server's own or asked of a node through
GET /dashboard/specs/?child_id= (super admins). Eight new live icons
(CPU, memory, disk, gauge, terminal, network card, cache layers, power)
in the sheet's style._

* Merge pull request #264 from Hiddify-Official/feat/passkey-suggest-animation. 
  _feat(passkeys): animated how-it-works passkey suggestion_

* Feat(passkeys): animated how-it-works scene in the passkey suggestion. 
  _The suggestion after a password sign-in now shows, as one smooth loop,
how a passkey is added once (face/fingerprint check, key kept by the
device) and then used to sign in. Rounded frosted card, full-width
actions, still frame when the system asks for reduced motion._

* Merge pull request #265 from Hiddify-Official/fix/passkey-domains-safari-tab. 
  _fix(passkeys): other domains' passkeys on Safari through a tab_

* Refactor(passkeys): drop Skip This Domain from the other-domains dialog. 
  _Another domain is now a tap on its chip on top, and the close button
ends the dialog, so the Skip button had nothing left to do. The footer
shows only when it has something (the new-tab link where the step is
framed, or Done)._

* Feat(passkeys): live face-scan icon on the other-domains dialog. 
  _A vector face-scan glyph (own drawing on a 64-unit grid) replaces the
key icon in the middle of the dialog: its frame's corners breathe, a
light line with a soft trail sweeps down the face, the eyes blink and a
light ring pulses around its tile, all in the current domain's colour.
Still when the system asks for reduced motion; the green tick pops in
once the domain's passkey is added._

* Feat(passkeys): every panel domain as a coloured chip on the other-domains dialog. 
  _The dialog lists all of the panel's domains on top (My passkeys now
returns them), each in its own very light Apple system colour, with its
state (added, skipped, current, to do). A tap on a domain makes its
passkey right away (its tab on Safari, this page's own prompt for this
domain), so the steps no longer have to be taken in order. The card
takes the current domain's colour._

* Feat(passkeys): animated how-to and one-domain notice on the domain's passkey page. 
  _The page that adds the passkey on one of the panel's other domains (now
opened as a tab on Safari) shows a short loop of what happens: tap the
button, confirm with face/finger/screen lock, the key is kept. Three
steps light up with it, and a note says the passkey works only on this
domain. Frosted rounded card that scrolls instead of overflowing on
small screens; the framed button-only view is unchanged._

* Fix(passkeys): add the other domains' passkeys through a short tab on Safari. 
  _Safari (and every browser on iPhone/iPad) refuses to make a passkey
inside another domain's frame, so the step failed as if the prompt had
been closed. There the step now shows the panel's own Create Passkey
button, which opens the domain's step page in a tab; the page reports
back through window.opener and closes itself once the passkey is made,
so the admin lands back on the dialog, which moves to the next domain.
A frame that reports it is refused switches to the same tab flow, and
"Open in a new tab" uses it too._

* Merge pull request #266 from Hiddify-Official/fix/tgbot-admin-support-message. 
  _fix(tgbot): a support message from an admin's chat reaches the inbox_

* Fix(tgbot): a support message from an admin's chat reaches the inbox. 
  _When the chat that asks the free test is also an admin's (an admin testing
with their own Telegram account), the text sent after "Write a Message" was
taken as an admin command: it was deleted and never reached the inbox.
While the chat is writing to support, its next text or media now goes to
support first._

* Merge pull request #252 from Hiddify-Official/feat/telegram-bot. 
  _feat(tgbot): a redesigned Telegram bot for admins and users_

* Feat(telegram-bot): Advanced nodes and domains screens, node alerts and a morning report. 
  _With Advanced on, the status screen of operators gets Nodes (every server of
the panel, answering or not, CPU, RAM and disk) and Domains (whether each
name points to this server, certificate days left, failed renewals).
A remote node failing two checks in a row is told to the operators, and
again when it is back. Every admin gets a morning report of their users,
yesterday's traffic and, for operators, services, nodes and certificates;
each can turn it off in Settings._

* Feat(tgbot): Advanced mode, the owner's switch for the newest features. 
  _The bot stays as it is unless the panel's owner turns Advanced on in the
bot's Settings; then the newer features join: smart dates and greyed-out
buttons now, more to come. Inside Advanced, Reseller Bots and the
Subscribers Group have their own switches, off by default. Panel-wide,
kept in bot_pref (chat 0) behind a 30-second cache; only the owner sees
and changes them._

* Fix(tgbot): far dates stay text; a refused message does not turn rich off. 
  _Telegram refuses a smart date more than about 3 years ahead
(RICH_MESSAGE_DATE_INVALID, e.g. a 10-year package): such dates stay plain
text. A message refused for what it holds now goes classic by itself;
rich messages go off for a while only when Telegram does not know them._

* Feat(tgbot): smart dates and greyed-out buttons. 
  _Dates and times use Telegram's date_time entity (<tg-time>): each person
sees them in their own language and time zone (expiry date, last online,
message times, history days, backup, status, outage, live card, chart
peak); a day alone is set at noon so no time zone moves it. Buttons that
do nothing are greyed out (DisabledButton): the page shown, the filter,
period and language already chosen, a free test waiting or used._

* Feat(tgbot): the admin panel opens full screen from the bot. 
  _The bot's sign-in page asks Telegram for full screen on a phone and marks
the tab (sessionStorage, nothing in the address); the admin panel, so
marked, loads Telegram's script, keeps full screen and moves its layout
below Telegram's floating buttons and the notch (--safe-top from
Telegram's safe-area variables). A plain browser is unchanged._

* Feat(tgbot): the backup as one rich message, its file on top. 
  _The backup file, its card and the panel's links as soft buttons inside
one rich message; the classic document if Telegram refuses it._

* Feat(tgbot): a redesigned Telegram bot for admins and users. 
  _A full upgrade of the panel's Telegram bot, for admins and for the people
using their accounts.

For admins:
- A keyboard by the message box (Users, New User, Server Status,
  Bandwidth, Support History, Send Message, Free Test, Settings, Menu),
  filtered by the admin's level; every screen has Back, one step at a
  time, and the chat keeps one screen at a time.
- Users list: two lines per user, tabs with counts, sorting, paging,
  search; buttons coloured by the account's state.
- Server status: system, resources, network and place, every panel
  service with its run time, memory and restarts, users and traffic.
- Bandwidth chart (24 h, 7, 15, 30 days; split by node, average, peak,
  change); hourly traffic is kept in redis for the 24-hour view.
- Support history by day (expandable quotes), Reply, Read Later.
- Send Message to all users, or to one by panel name, Telegram ID or
  @username (usernames the bot has seen).
- New User: one or a custom count (NAME-01, NAME-02 …; more than ten as
  one file of links).
- Settings: language, backup (owner), silent notifications.
- Backup message: the file named by date and time, a tidy card and the
  panel's links as coloured buttons.

For users:
- Account card, setup guide, connection doctor, usage chart, usage
  alerts, settings, live card (Telegram widget, or a pinned card).
- Support: messages reach the admin only via Write a Message (text or
  media), receipts, history by day, End Chat; the admin stays hidden.

Everywhere:
- Buttons inside the message as soft pills (Telegram rich messages,
  Bot API 10.3), with a classic keyboard fallback; cards and charts as
  one rich message with their picture.
- 28 languages; /start in the command list; a blue Menu key.
- The bot's Open button (Main Mini App) link in the owner's settings;
  Mini App sign-in tightened (one hour, no Telegram data on the admin
  panel address, earlier session closed)._

* Fix(i18n): translations the release left empty, and fall back to English for empty ones. 
  _make prepare (run by make release) adds every new msgid with an empty string to
the non-English files and the key itself as the English text. The JSON loader
kept "" in the catalog, so gettext returned it instead of falling back: the
Inbox menu item had no text in my/pt/ru/zh, and several labels were blank in
every language.

- json_translations.flatten skips empty strings, so a placeholder falls back
  to English instead of showing nothing.
- Fill the placeholders: admin.menu.inbox/broadcast, domain.reality.no_x25519,
  the Telegram web proxy settings, and real English plus translations for the
  hidden settings that only had their key (acme_accounts,
  config_tester_disabled, openvpn_certificate/private_key, parent_sync_cursor,
  reality_sni_auto/spares).
- Keep the key order update_translations.sh writes, so the next make prepare
  changes nothing._

* Chore: Update submodule user_front to latest commit 36290676. 

* Merge pull request #251 from slavaolesik/feat/ip-info-honeypot-attackers. 
  _feat(admin): Complete IP Info: an Attacker flag from the NetAPI honeypot list_

* Feat(admin): Complete IP Info: an Attacker flag from the NetAPI honeypot list. 

* Merge pull request #247 from Hiddify-Official/feat/config-names-option-icons. 
  _feat(admin): logos and icons for settings options, Title Case labels_

* Feat(admin): Safari and Firefox logos in uTLS; settings lists show every option. 
  _- uTLS's Safari and Firefox options show the browsers' current full-colour
  logos, like Chrome and Edge. All four now come straight from the
  @browser-logos packages (github.com/alrra/browser-logos: chrome 2.0.0,
  edge 2.0.7, safari 2.1.0, firefox 3.0.10) instead of copies in the repo.
- Settings selects open tall enough for all their options (min(26rem, 60vh)
  instead of PrimeVue's 14rem): uTLS's nine options no longer hide Safari,
  Firefox, Random and Randomized below an inner scroll._

* Feat(admin): real Chrome and Edge logos in uTLS, a larger XRay logo. 
  _- uTLS's Chrome and Edge options show the browsers' current full-colour
  logos, vector SVGs from github.com/alrra/browser-logos (@browser-logos/chrome
  2.0.0, @browser-logos/edge 2.0.7), as option icons of a new kind (logo).
- XRay's star is larger on its tile (0.95rem → 1.2rem), so it reads as a logo.
- uTLS's "random" / "randomized" labels are capitalised (values unchanged)._

* Feat(admin): XRay and Hiddify Core options show their own vector logos. 
  _- Option icons can be a brand logo (BrandGlyph.vue): XRay's four-pointed star,
  redrawn as a vector from the measured geometry of Project X's logo (four
  quarters split by a thin cross, each turned 90°), in the text colour; and
  Hiddify's blue hexagon with the white Hiddify mark (the app icon's shapes).
  Common Proxy Core's XRay and Hiddify Core options use them.
- Spelling in that setting, all languages: "XRay", "Hiddify Core (Sing-Box)"._

* Fix(admin): Title Case for the XHTTP different upload/download setting. 

* Feat(admin): Config Names options get their own colour icons. 
  _- domain_label_mode's options take option icons on soft tiles, as the other
  selects do: a lock (Private), an eye that does not see (Masked), the globe
  (Full Domain Name); the description's markers get the same icons.
- English label and options in Title Case ("Config Names", "Full Domain
  Name"); the example values lose the emoji inside their brackets, which had no
  icon and showed as "( CDN K7Q)" (all languages)._

* Merge pull request #250 from Hiddify-Official/feat/status-details. 
  _feat(admin): Check Status details as cards, smooth glide to the top_

* Merge branch 'dev' into feat/status-details. 

* Merge pull request #249 from Hiddify-Official/feat/proxy-filter-colour-dots. 
  _feat(admin): colour dots in the proxy and base config filters_

* Feat(admin): colour dots in the Base Configs' Side and Enabled filters. 
  _The Side filter shows Server in sky and Client in orange, the colours the
Templates page gives Server Inbound and Client Outbound; the Enabled filter
shows Enabled green and Disabled red, as on the Proxies page. (The Core filter,
and the Templates page's Core and Category filters, already had their dots.)_

* Feat(admin): colour dots in the Enabled and Mode column filters. 
  _The Enabled column's filter shows a green dot for Enabled and a red one for
Disabled; the Mode column's filter shows each mode in the same colour as the
quick Mode filter above the list._

* Feat(admin): colour dots in the Proxies page's quick filters. 
  _The quick filters above the proxies list (Protocol, Transport, Mode, Server
Core, TLS, Domain Modes) show a colour dot before each option, as the column
filters (Categories, Protocol, Server Core) already do, in the colour each
value already has in the list: protocols and cores as their tags (protoColor),
transports, TLS layers, modes and domain modes as their category tags
(categoryColor). "Other" takes a neutral gray._

* Merge pull request #248 from Hiddify-Official/fix/table-page-size-options. 
  _feat(admin): Users-style pager for the paged lists_

* Feat(admin): paged lists get the Users page's pager. 
  _Base Configs, Templates, Custom Proxies and Template Variables now page with the
Users page's PageScrubber (the bar to drag through the pages, page numbers,
Previous / Next, "page [n] of N", "Showing a–b of N") plus a small rows-per-page
choice, through a shared TablePager in DataTable's #paginatorcontainer slot, so
the tables keep their own paging, sorting and filtering. A list that fits on
its smallest page shows no pager at all (no empty bar). New string
common.rowsPerPage (en, fa)._

* Fix(admin): Base Configs' page-size select shows its default (15) 
  _The list showed 15 rows per page by default but offered 10 / 25 / 50, so the
paginator's page-size select was empty. It offers 15 / 25 / 50 now: the default
stays (all base configs on one page) and the select shows it. The other paged
lists already default to one of their options._

* Merge pull request #246 from Hiddify-Official/fix/theme-switch-flash. 
  _fix(admin): bright flash when switching to Liquid Glass in dark mode_

* Fix(admin): no bright flash when switching to Liquid Glass in dark mode. 
  _Liquid Glass paints the page with the registered --lg-base, which flows over
0.8s. Outside the theme it had no value, so it sat at its light initial value:
entering Liquid Glass in dark mode flowed from light to the dark base, a
bright flash (most visible from Smart Caddy). --lg-base now has the mode's own
base outside the theme too (only Liquid Glass uses it), so the switch starts
from the right color. Mode and color changes inside the theme still flow._

* Merge pull request #245 from lymanjre/fix/fa-settings-translations. 
  _fix(i18n): match the Persian and English texts of three settings_

* Fix(i18n): match the Persian and English texts of three settings. 
  _- HTTPUpgrade (fa): add the warning the English text has: not available in
  Xray based clients, only Hiddify, Singbox and V2fly; fix the "Read more"
  anchor (#http-upgarde -> #http-upgrade)
- Hysteria (fa): the label says Hysteria 2, as in English
- Show Usage in Sublink (en): the fake config also shows the days left,
  as the Persian text says and as the subscription shows_

* Merge pull request #244 from Hiddify-Official/fix/templates-side-list-height. 
  _fix(admin): templates side list cut although it has room_

* Fix(admin): the templates side list uses the room it has. 
  _The list beside the Base Config / Template / Custom Proxy editors was capped at
min(60vh, 32rem), so it was cut (e.g. after "Protocol: SS") even with empty
room below, and the rest was only reachable by an inner scroll with a hidden
scrollbar.

- Beside the editor (≥1280px): the panel is sticky, as tall as the window
  allows, and the list takes all the room under the search, scrolling inside
  only when it still does not fit.
- One column (phones, small windows): no cap; every template is listed._

* Merge pull request #243 from Hiddify-Official/fix/address-chips-android-enter. 
  _fix(admin): Enter in the IP field jumps to Extra Params on Android_

* Fix(admin): Enter in the IP field no longer jumps to Extra Params on Android. 
  _On Android (Chrome, Samsung Internet, Firefox) the keyboard showed "Next" for
the IP chips field of the domain dialog: it sends no Enter, it moves the cursor
to the form's next text field (Extra Params). iOS shows "return", so Safari
was fine. Android keyboards also send most keys as "Unidentified", so a space
or comma did not make a chip either.

- enterkeyhint="enter": the keyboard shows Enter, which adds the typed address
  and keeps the cursor in the field.
- Enter in this field never submits the form (an empty field neither).
- Separators (space, comma, semicolon, newline) are found in the text as it
  changes, not only in keydown, so chips also form on Android keyboards.

Used by the domain dialog's CDN IP editor and the scanner's IP list._

* Merge pull request #242 from Hiddify-Official/fix/dashboard-tile-overlaps. 
  _fix(admin): dashboard chart labels overlap and reverse in Persian_

* Fix(admin): dashboard chart labels no longer overlap or reverse in Persian. 
  _- The network tile's Upload / Download labels used inset-inline-end, so in
  right-to-left pages they moved onto the value axis (which charts keep on the
  left in every language) and covered its numbers. They stay on the right now.
- Value-axis ticks are isolated left-to-right (LRI … PDI): a right-to-left
  canvas drew "5.00 Mb/s" as "Mb/s 5.00".

Checked with a script over every dashboard tile (DOM text and the labels the
charts draw): no overlaps, nothing outside its tile, no reversed number+unit,
in English and Persian at 390, 820, 1024 and 1440 px._

* Merge pull request #241 from Hiddify-Official/feat/dashboard-color-icons. 
  _feat(admin): colour info and pencil icons in dashboard node rows_

* Fix(admin): the pencil icon lines up optically with the info icon. 
  _A diagonal pencil's weight (band and eraser) sits up-right of its box's centre,
so beside the round info icon it looked higher. Its drawing moves a little
down-left: its weighted centre is now within 0.1 px of the circle's centre._

* Feat(admin): colour info and pencil icons in the dashboard's node rows. 
  _The node rows' info button becomes a light-blue circle with a white i, and the
rename button a real yellow pencil (eraser, metal band, wood and graphite tip),
both drawn as vectors (ColorGlyph.vue), a little larger, with a soft spring on
hover and press._

* Merge pull request #240 from Hiddify-Official/feat/scanner-vpn-notice. 
  _feat(admin): clearer VPN notice in the scanner, smooth Check Again_

* Feat(admin): the scanner's Check Again checks in place, smoothly. 
  _"Check Again" no longer empties the network card (a skeleton, the notice gone,
the page jumping). The card keeps its content while the panel looks again (at
least 0.9 s): the button reads "Checking…" with a turning arrow, a soft light
sweeps over the notice and the icon breathes. Still on a VPN: the notice gives
a short soft shake. VPN off: the notice folds away and the page rises smoothly._

* Feat(admin): a clearer, iOS-style VPN notice in the scanner. 
  _The one-line warning becomes a notice that says what to do and why: a title
("Turn off your VPN for this scan"), why it matters, the two countries side by
side (this device ≠ your users, with flags), two numbered steps, a "Check
Again" button that looks the network up again, and a line for admins who are
really abroad without a VPN. Shown when it was before (the browser's country is
not the panel's)._

* Merge pull request #239 from Hiddify-Official/feat/users-select-page. 
  _feat(admin): users' header checkbox selects the page, count selects all_

* Feat(admin): users' header checkbox picks this page; the bulk count picks every page. 
  _The table's header checkbox (and the phone cards' select box) now picks only
the users of the page on screen (10, 50… as the page size says; everyone when
not paged). The bulk bar's count becomes the "every page" checkbox: it shows
"Select all N users" and picks every user the filter / search shows; once all
are picked, it clears the selection._

* Merge pull request #238 from Hiddify-Official/feat/vector-company-logos. 
  _feat(admin): vector logos, company tag and location map in IP sheet_

* Fix(admin): the IP sheet's map popover is centred in every language. 
  _It was placed under the pin, so in right-to-left languages (the pin on the
right) it stuck to the right edge. It is now centred on the sheet; it still
grows out of the pin._

* Feat(admin): a vector server logo for companies without a logo in the IP sheet. 
  _A company with no logo of its own (no vector logo, no website icon) shows a
rack of three servers on a network hub instead of its initial, drawn as a
vector, its green lights blinking softly one after another._

* Fix(admin): the company tag and the place line up in one column in the IP sheet. 
  _The company tag gets a small building icon; it and the place's pin share one
column, so both icons and both texts start at the same x. The tag's outline is
an inset shadow, which takes no room._

* Feat(admin): vector company logos, a company tag and a location map in the IP details sheet. 
  _- Well-known hosting and network companies (Hetzner, OVH, DigitalOcean, Vultr,
  Akamai/Linode, Cloudflare, Google Cloud, Ionos, Scaleway, Contabo, …) get
  their vector logo from the simple-icons package (CC0-1.0, only the icons used
  are bundled), in their own colour; near-black logos turn white in dark mode.
  Other companies keep their website's icon, now preferring its SVG icon.
  The logo stands on its own with a very light shadow, no white tile.
- The company's name sits in a faint tag of the brand's colour (a label, not a
  button), one step larger.
- The pin before the server's place breathes all the time and opens a small
  iOS-style popover with a vector map of the place (Natural Earth countries
  via world-atlas, drawn with d3-geo, loaded only when a map first opens), the
  coordinates and an "Open in Maps" link. Escape or a tap outside closes it._

* Merge pull request #236 from Hiddify-Official/fix/tile-tip-outside-tap. 
  _fix(admin): dashboard tooltips close on a tap outside them_

* Fix(admin): a chart's card closes on a tap outside the chart. 
  _Touch keeps a tapped chart's card up; it closed on a scroll only, so opening the
menu (a button that takes no focus) left it over the menu._

* Fix(admin): a tile's card closes on a tap outside it. 
  _On a phone the card opens on the tile's focus; the menu button (and others) take
no focus on iOS, so the tile kept it and its card stayed over the opened menu._

* Merge pull request #235 from Hiddify-Official/feat/topbar-hexagon-logo. 
  _feat(admin): hexagon logo in the top bar, in the theme colour_

* Feat(admin): the hexagon logo in the top bar, in the theme's colour. 
  _One logo for every theme: the app icon's white glass tile (the same picture in
every colour, 256 px), with the ring and the logo drawn as vectors in
--p-primary-color, so it follows the theme and its colour._

* Merge pull request #233 from Hiddify-Official/fix/caddy-ip-sheet. 
  _fix(admin): IP details sheet in Smart Caddy and Liquid Glass_

* Fix(admin): IP details cells visible in the Liquid Glass theme. 
  _The cells took more of the sheet's white glass and vanished into it; they now
use Apple's grey system fill with a glass rim, and the segmented control a
grey track with a bright lens._

* Fix(admin): IP details sheet bright in the Smart Caddy theme. 

* Merge pull request #232 from Hiddify-Official/feat/dashboard-chart-views. 
  _feat(admin): dashboard chart styles, custom period and live tiles_

* Fix(admin): sparkline tip closes on scroll and on a cancelled touch. 
  _A finger that started a scroll on a tile's sparkline cancelled the pointer, which
never sent pointerleave: the fixed tip stayed on the screen while the page moved._

* Fix(admin): tile changes rounded to one decimal. 

* Feat(admin): top tiles follow the chosen period and name what they cover. 
  _Online users stays live (marked Live); the other tiles show the period's usage
against the period of the same length before it, its daily average against its
last day, and its busiest day. The API is asked for both periods; the usage
trend's peak day is the period's own._

* Fix(admin): chart windows bright in the Smart Caddy theme. 

* Fix(admin): chart types in one grid, no half-empty group boxes. 

* Feat(admin): chart style window in the iOS 27 style, live type drawings. 
  _- Floating glass sheet, centred title between round glass reset and close buttons
- A large live preview of the chosen type; the chosen tile's drawing moves itself
  (points rise and fall, bars grow, candles change, the ring fills)
- Palettes as glossy squircles of their colours
- Opening the window closes the tile's own numbers card_

* Fix(admin): speedometer scale under the dial's ends, clear of the needle. 

* Feat(admin): dashboard chart styles, custom period, tile faces and network views. 
  _- A style window on every chart: 13 chart types (line, smooth, step, markers, area,
  baseline, column, lollipop, dots, candles, hollow candles, Heikin Ashi, high-low),
  colour themes, grid and average line; kept per tile in the browser
- A period window beside the 7/30/90/180 days: quick periods and a from-to calendar
  in the page's calendar (Persian in Persian), cut from the API's days
- The four top tiles pick their face: a small chart, a ring or a bar pair against
  the previous period, and their colour
- The network gets its own panel: mirror, overlay, speedometers and numbers
  (now, average, peak, p95, transferred)_

* Fix(admin): calendar labels at text size; rings and ranked bars centred in their tile. 

* Fix(admin): dashboard gauges without the line chart's labels; centred calendar. 

* Feat(admin): dashboard tiles switch between chart views. 
  _Each chart tile gets an iOS-style view switch (its choice kept per tile in the
browser) and new views drawn for it:
- usage trend: bars, area, running total, a calendar heatmap, the week's rhythm;
- users trend: area, bars, calendar, week's rhythm;
- usage and users comparison: bars, activity rings, ranked bars;
- the servers' live charts: lines, gauges (a ring per server, up/down meters for
  the network), bars.
The calendar and rhythm name the day under the finger or the mouse; views ease
in when switched; the tiles' header controls wrap instead of overflowing._

* Fix(admin): the Actions glide does not leap after a slow frame. 
  _Its progress now follows a clock of its own that a frame moves at most 20ms
on: the frame that builds the run panel (about 100ms) paused the glide briefly
instead of making its first step a leap._

* Fix(admin): the Actions glide keeps the browser's scroll anchoring. 
  _Switching anchoring off undid the browser's own adjustment for the run panel in
one frame (a jump); the glide now starts from where the browser keeps the page._

* Fix(admin): the Actions glide to the top runs once, from where the page is. 
  _showRunPanel runs twice when an action starts (the click, then the running-
action check), so two glides fought over the first frames (a jolt down and
back). A second call now joins the glide under way, and the starting point is
read in the glide's first frame, once the run panel above is laid out._

* Feat(admin): Actions glide smoothly to the top when an action starts. 
  _Starting an action (Check Status, Apply…) jumped to the top of the page in one
frame. It now glides there (ease-out, 300–700 ms by distance) with a frame by
frame scroll of its own, which, unlike the browser's smooth scroll, does not
stop short while the run panel appears above. Reduced motion keeps the jump._

* Feat(admin): status details: reverse Hiddify logos, larger marks, rpxy icon. 
  _- Hiddify Core and Hiddify Panel use the hexagon's reverse look (as the top
  bar's logo): a ring in the colour, white inside, the mark in the colour
  (black for the core, blue for the panel).
- Thin or airy marks are drawn larger on their tile (XRay, WireGuard, MySQL,
  HAProxy, Telegram); MySQL's dolphin takes MySQL's darker blue so it reads.
- Reverse Proxy (rpxy): two arrows, there and back._

* Feat(admin): status details show the services' real logos. 
  _Each service in the status details shows its real, current logo as an app
icon: MySQL, Redis, HAProxy, Telegram and WireGuard from the simple-icons
package (CC0-1.0, in their brand colours) on a white tile; XRay's four-pointed
star; Hiddify Manager's hexagon, black for Hiddify Core and blue for the
panel (ServiceLogo.vue). Other services keep their icon._

* Feat(admin): Check Status shows its result as cards (Show Details) 
  _After "Check Status", the run panel offers "Show Details" instead of "Show
Log": the page glides down to the status drawn as iOS-style cards that rise in
one after another — a summary (all services running, or how many are down,
with a tick per service), where the server reaches the internet from (flag,
city, provider, its address with a copy button), WARP when it is in use, and
every service as a row of a grouped list (its own icon, a readable name, a
breathing status dot). The raw log is one tap away below the cards. The text is
read by status-parse.ts from what scripts/status.sh prints; other actions keep
"Show Log". New strings apply.details.* (en, fa)._

* Merge pull request #237 from Hiddify-Official/fix/app-names-recommended. 
  _fix(user): app names without "app", Recommended for Hiddify_

* Fix(user): app names without "app" and a recommended flag for Hiddify. 
  _The app list of the user page showed "HiddifyApp" and "Sing-box app". The two
names are now "Hiddify" and "Sing-box" in every language.

The "Recommended" mark was set in the user page by comparing the app title with
"Streisand" or "Hiddify Next", so it no longer matched. The apps API now sends
a `recommended` flag (Hiddify and Streisand), and the page shows the mark from it._

* Merge branch 'dev' of github.com:hiddify/hiddifypanel into dev. 

* Merge pull request #231 from Hiddify-Official/fix/chart-time-labels. 
  _fix(admin): keep the live charts' time labels apart on phones_

* Fix(admin): the dashboard's live charts keep their time labels apart. 
  _The CPU, RAM and network charts labelled their time axis "06:19:02 PM", up
to five on a phone, and the labels ran into each other. They now use a
24-hour clock ("18:19:02", the seconds stay: the charts span a minute or
two), keep at least 18 px between labels (Chart.js skips one rather than
overlapping), and show at most four on a phone._

* Fix(proxy): keep the v12 Shadowsocks port after upgrade. 
  _The proxy was given a generated port and the old one stayed reserved, so a domain could not use it._

* Fix(user): point the NekoBox download at the phone build. 
  _The 1.4 release renamed NB4A-*-x86_64.apk, so the user page link 404s._

* Merge pull request #230 from Hiddify-Official/fix/apply-running-after-update. 
  _fix(admin): show an update as finished only once it is really over_

* Fix(admin): an update is shown as finished only once it is really over. 
  _The update prints "Finished!" before its last steps (it applies the configs
and restarts the panel after it), and the installer it runs prints its own
"Finished!" midway. The run panel took the first mark as the end and said
"Update finished", while hiddify-update was still running, so closing it
showed "Something is running on the server right now". The log endpoint now
reports finished only when the mark is there and no action writing that log
is still running (its systemd unit active, or its installer lock held)._

* Merge pull request #229 from Hiddify-Official/fix/passkey-ip-notice. 
  _fix(admin): a clearer passkeys note when My Account is opened on an IP_

* Fix(admin): a clearer note when My Account's passkeys are opened on an IP. 
  _The note was one long blue paragraph. It is now a soft card: a short title
(the page is open on an IP address), one line on why (browsers allow passkeys
only on domain names, so here you sign in with your password), the address
in a small tag, and a button that opens this same page on the panel's
domain, where the passkey works._

* Merge pull request #228 from Hiddify-Official/feat/node-ip-info. 
  _feat(admin): IP details sheet for servers and nodes on the dashboard_

* Fix(admin): the Complete IP Info glide stops with the pill near the top. 

* Feat(admin): a small Complete IP Info pill that glides the sheet; Tor from Onionoo. 
  _The Complete IP Info button is now a small pill with its arrow in a little
circle that turns. Opening it glides the sheet down so the section comes
into view as it unfolds; closing glides it back (an eased scroll of our
own, the same in every browser).

Tor exits now come from the Tor Project's Onionoo (its data is CC0) with the
relay lookup that was already made, not from the exit list, which has no
published terms. The footer credits MaxMind in the words its GeoLite EULA
asks for._

* Fix(admin): Complete IP Info checks only the server's own certificates. 
  _Reality and fake domains hand out another site's certificate, so they are
left out of the certificate check; the server's default certificate gets a
name of its own; the flag badges no longer share a class with the sheet's
error state. The cached details are looked up again (new cache key)._

* Fix(admin): Complete IP Info starts closed each time the IP sheet opens. 

* Feat(admin): Complete IP Info: every flag of a server's address, by category. 
  _A "Complete IP Info" button in the IP sheet opens, in place, 21 flags in
four groups (network, anonymity, behaviour and threats, security and web),
each with its own live vector icon, a short description, its source and a
yes / likely / no / not checked badge.

Sources, all free for commercial use: the Tor Project (Onionoo, exit list),
Apple's iCloud Private Relay ranges, the bot ranges Google, Bing, Apple and
OpenAI publish, the Spamhaus DROP download (credited; a week between
downloads) and abuse.ch Feodo Tracker / SSL Blacklist (CC0); three checks of
the server itself (TLS certificates on 443 for each of its domains, an open
directory on its web root, the IPFS port); and "likely" signs read from the
AS, network names and reverse DNS. Not added, for want of a source with
clear commercial terms: spam, recent abuse, known attacker (blocklist.de,
SpamCop), nor the flags no open source can tell.

The address details are now kept 7 days (was 72 hours), here and in the
browser._

* Refactor(admin): the IP sheet's flag uses the one cloth. 

* Feat(admin): the IP sheet's flag flies in a steady wind. 

* Fix(admin): the envelope icon's letter is a white card that clearly rises. 

* Fix(admin): the envelope icon's letter rises in front of the open flap. 

* Feat(admin): IP sheet icons come alive the way their thing would. 
  _The icons were font glyphs, so they could only be nudged as a whole. They are
now drawn as SVG in parts (LiveIcon), each with its own motion: the clock's
hands turn, the envelope opens and a letter rises, a pen writes the language's
lines, the globe turns, the server's lights blink, smoke rises from the house,
windows light up, the pin drops and bounces, the map folds, the compass needle
settles, the phone rings, a coin drops into the wallet, and so on (26 icons).
Only the parts move; the icon's tile keeps its size. On a desktop it plays
while the mouse is on the icon; on a touch screen a tap plays it once through
and it ends where it started._

* Feat(admin): a tap brings an IP sheet icon alive on touch screens. 
  _Touch screens have no hover: a tap on an icon plays its glyph's motion for
about 2.6 seconds and it then settles by itself (the tile keeps its size).
Also puts the file back in the project's code style (single quotes, no
semicolons) after an earlier formatter run with the wrong defaults._

* Fix(admin): IP sheet icons move only their glyph, only under the mouse. 
  _No more springy pop, growing tiles or row highlight: an icon comes alive only
while the mouse is on that icon, and only its glyph moves, softly, in its own
way; the icon's tile keeps its size._

* Feat(admin): pull the IP sheet down to close it; icons come alive on hover. 
  _On a phone the sheet follows the finger down from its top (or from anywhere
once its content is scrolled up) and closes past a quarter or on a flick,
else springs back; the close button gives way to a clearer grabber. On
desktop each icon pops and then keeps its own small motion while hovered
(globes spin, markers bounce, phones wiggle, clocks tick), and the logo tilts._

* Fix(admin): IP details find the company's logo and its known hosting networks. 
  _The logo comes from the icons the company's home page names (largest first),
then the usual paths. An address is a datacenter one also when its owner is a
company the hosting list knows (under another AS), or by its AS name._

* Feat(admin): IP details sheet for servers and nodes on the dashboard. 
  _An (i) after each name opens an iOS-style sheet: the company's logo and the
country's waving flag, each IPv4/IPv6 address with its reverse DNS, what kind
of network it is (datacenter, likely VPN/proxy, Tor exit, mobile, residential,
public), the network and AS with their registration, the location, the abuse
contact and the server's domains.

Open sources only: the panel's GeoLite2 databases, RDAP at the regional
registries (IANA bootstrap), the Tor Project's exit list, bad-asn-list (MIT)
and the company's own favicon. Each address is kept 72 hours in Redis (new
GET nodes/<id>/ip-info/), and the browser keeps the answer as long._

* Merge pull request #226 from Hiddify-Official/feat/waving-flags. 
  _feat(admin): waving cloth flags for servers and nodes_

* Feat(admin): one calm cloth for every waving flag, that never loops. 
  _The flags repeated a short loop, and the ripples were quick. There is now one
cloth for all of them (the gust variant is gone): the wind rises and falls
slowly (7.6 s with a 12.3 s drift), lifting the cloth and its ripples, two
soft ripples of different pace (1.7 s and 2.9 s) run to the flying end, and
the end rocks at 2.3 s and 3.7 s. No period divides another, so the nearest
repeat is over half a minute away, and the bottom corner moves a third as
fast as before. The shape keeps the measured reference's means. Each flag
starts at its own moment, so neighbours do not move as one, and the sheen
crosses only now and then._

* Feat(admin): a steady-wind flag with a leaning end and a sheen. 
  _A second cloth, measured from a second reference: it never straightens, its
top edge falls to 0.58 of its height at the flying end and the bottom corner
drops 0.24, quick small ripples (0.8 s) run along it, and the end's two
corners move opposite each other, so the flying edge keeps leaning. Against
the measured clip its edges are within 1-6% of the flag's height (10% at the
curling top corner). FlagIcon takes it with wind="steady", lays each slice
leaning like the cloth, and adds slanted light bands with a travelling sheen.
The default (the gust) is unchanged._

* Fix(admin): paint the waving flag on a canvas at twice the screen's resolution. 
  _Bending the picture with SVG pieces left its lines stepping where the cloth
narrows (a piece can only be slanted, and hundreds of them a frame are too
slow). The flag is now painted on a canvas at twice the screen's pixels, in
slices one canvas pixel wide placed on the cloth, then the light and shade and
the outline. No steps or seams, the same in every browser, sharp up to a 2x
zoom, and far lighter than the SVG mesh. A flag that must not move is drawn
flat with its outline._

* Fix(admin): waving flag as a triangle mesh, cut to the cloth's outline. 
  _Strips met only along their top edge, so the picture stepped a little towards
the flying end, and their overlap poked out of the outline. Each strip is now
two triangles that stay on the cloth, so neighbours meet along whole edges;
the picture is cut to the outline's own path; and the number of strips follows
the flag's size on screen (14 to 48)._

* Feat(admin): waving flags fly like cloth, after a measured reference. 
  _The cloth now follows a 3 second loop measured from a reference animation:
the pole edge is fixed, the cloth falls away towards its flying end (top edge
0.62 of its height, half as tall and 7.5% narrower there), a wave runs to the
end, which flaps, and a gust pulls it flat once a loop. Against the measured
outlines the model is within 2-8% of the flag's height.

Quality: the strips overlap, so no seam shows between them; the flag's picture
is drawn once at twice the screen's resolution, the same in every browser; and
one dark vector outline runs around the cloth._

* Style(admin): FlagIcon back in the project's code style. 

* Fix(admin): waving flag shading as one soft gradient, smoother cloth. 
  _Light and shade were flat per strip and showed as bands between strips; they
are now one gradient across the cloth. The outline is one path along the wave
(it broke at each strip), the cloth has 48 strips, and it renders at
geometric precision, so it looks soft and sharp-free on Retina screens._

* Fix(admin): waving flags drawn as vector cloth with real wind. 
  _The flag is now drawn inside an SVG: 32 thin strips, each skewed along the wave
so neighbours share their edges and the cloth is one smooth surface, with light
and shade that follow the folds. No CSS filters or per-strip layers, so it stays
sharp at any size (the old strips stepped and looked pixelated). The wave grows
from the pole to the flying end with a faster ripple on top; one shared loop
animates every flag on screen and stops off screen or with reduced motion._

* Feat(admin): waving flags for servers and nodes on the dashboard and Nodes page. 
  _FlagIcon gets a waving mode: the flag is cut into thin strips that rise and
fall one after another, more the further from the pole, with a light that
follows the wave. The dashboard's node cards move from flag emoji to FlagIcon
(the same SVG flags as the Nodes page, also on Windows) and both wave._

* Merge pull request #225 from Hiddify-Official/fix/toast-below-topbar. 
  _fix(admin): toasts below the top bar, in the style of iOS banners_

* Feat(admin): toasts in the style of iOS banners, glass in the glass theme. 
  _A neutral rounded card on a frosted material with the colour only in a round
icon (Apple's system colours), a round grey close button, a dark variant, and
the iOS spring as it slides down from the top centre. In the glass theme the
toast is clear glass with the bright rim along its top._

* Fix(admin): show toasts below the topbar, also in the installed app. 
  _PrimeVue puts top: 20px inline on the toast, so the 100px rule never applied:
toasts covered the topbar, and in the installed app on a phone with a notch
they went up under the status bar. They now open just below the topbar, which
already grows by the status bar's height (--safe-top)._

* Merge pull request #222 from Hiddify-Official/fix/account-title-case. 
  _fix(i18n): title case for admin titles, buttons and labels_

* Fix(i18n): title case for the remaining admin buttons, dialog titles and labels; fix English typos. 

* Fix(i18n): title case for admin panel titles, buttons and labels. 

* Fix(i18n): title case for the My Account page's titles and buttons. 

* Merge pull request #219 from Hiddify-Official/fix/pwa-status-bar-standalone. 
  _fix(pwa): status bar changes for the installed app only_

* Fix(pwa): manifest theme_color is the user page's header color. 
  _Android paints the installed app's status bar with it: Chrome ignores a
theme-color this light from the page (#eaecf7), but takes the manifest's.
The admin page sets its own theme-color in the installed app._

* Fix(admin_v2): the installed app's status bar follows the topbar's color. 
  _Android paints an installed app's status bar with theme-color, which was a
fixed dark #1a1b21 over the blue topbar. In the installed app only, it now
takes the topbar's color on load and after every change of theme, color or
mode (see-through bars laid over the page's color, settled after Liquid
Glass's 1.2s color flow). A browser tab keeps the page's theme-color._

* Fix(pwa): status bar changes for the installed app only. 
  _- admin_v2: viewport-fit=cover is added by the script that already runs in
  the installed app only, and --safe-top and the topbar without its light
  top edge apply there only, so a browser tab (landscape too) is as before.
- user page: apple-mobile-web-app-capable, without black-translucent: with
  it iOS 26 moves the installed app's page up under the status bar but
  draws nothing in a status-bar-high strip at the bottom of the screen. The
  status bar takes the page's background (the header's color, set in
  hiddify-user-front)._

* Merge pull request #224 from Hiddify-Official/feat/dashboard-rename-server. 
  _feat(admin): rename servers and nodes from the dashboard_

* Feat(admin): say a node is being checked before it can be renamed. 
  _Until it is known whether this panel can reach the node, its pencil opens a
small popover saying it is being checked. When the check ends with the popover
still open, it turns into the reason, or into the rename itself when allowed._

* Feat(admin): one rule for when a node can be renamed, on both pages. 
  _A rename reaches the node only when this panel can reach it and the node's panel
is 14.0 or newer (older ones lack the node-name API). nodeRenameBlock holds that
rule for the dashboard and the Nodes page: the pencil explains why only in those
two cases, and allows the rename otherwise (also while not checked yet)._

* Feat(admin): Nodes page explains why an unreachable node can't be renamed. 
  _As on the dashboard, the pencil of a node this panel can't reach opens a small
popover that says why, not the rename field. The popover logic (centred on the
card, arrow on the pencil, gliding between cards, easing in) moves to a shared
useCardPopover composable with its styles in _card-popover.scss._

* Fix(admin): rename popover follows the pencil, sits mid-card and eases in. 
  _Tapping another pencil while the popover was open changed its text but left it
by the first one: it now glides to the new pencil. On a phone it is centred on
the node's card (arrow still on the pencil) and never runs off the screen, and
it eases in from its arrow._

* Feat(admin): explain instead of renaming an offline node on the dashboard. 
  _The pencil of a node that is not connected opens a small popover that says
why it can't be renamed now (it would only change here), not the rename form._

* Feat(admin): rename servers and nodes from the dashboard; pulse the node dot. 
  _A pencil after each name on the dashboard opens a small popover to rename it.
Nodes use the existing rename (here and on the node); this server's name is
kept on its own child row and shown instead of "This server" once set (empty
goes back to it). The coloured dot before each name now pulses slowly, by
opacity only, so its size stays the same._

* Merge pull request #223 from Hiddify-Official/fix/menu-swipe-flash. 
  _fix(admin): stop the page blinking after the menu is swiped open_

* Fix(admin): stop the page blinking after the menu is swiped open. 
  _The mask's fade-in animation was switched off only while dragging and settling;
when settling ended it started over and the mask blinked. A menu opened with a
finger now keeps the animation off until it closes._

* Merge pull request #221 from Hiddify-Official/fix/sparkline-touch-tooltip. 
  _fix(admin_v2): dashboard tile and chart cards on touch_

* Fix(admin_v2): close a dashboard tile's card on scroll on touch. 
  _The card sits on <body> and PrimeVue only follows scrolling parents, not
the page itself, so on touch the open card stayed put while the tile
scrolled away. A scroll now blurs the tile, which closes its card._

* Fix(admin_v2): one dashboard chart card at a time on touch. 
  _Touch never sends a pointer-left, so Chart.js kept a tapped chart's card
open, and a finger put on another chart to scroll opened a second one.
Opening a chart's card now closes the other one, and a page scroll
closes the open card._

* Fix(admin_v2): open the dashboard tile's details card on tap. 
  _On touch a tap sends mouseenter and click together, and the tooltip's
click handler closed the card at once, so only the sparkline's small tip
was left. On hover-less devices the card now opens on focus (the tile is
focusable) and closes on a tap elsewhere._

* Merge pull request #220 from Hiddify-Official/fix/account-default-lang-label. 
  _fix(account): show the panel's default language in My account_

* Fix(account): show the panel's default language in My account. 
  _The Select treats an empty value as nothing chosen, so the "Panel default"
option ("" in the API) showed an empty field and no tick. It now has a
value of its own that is sent as "" when saved._

* Merge pull request #214 from Hiddify-Official/feat/pwa-icons. 
  _feat(pwa): app icons per panel, App Color, one-step install guide_

* Feat(pwa): the admin app icon follows the panel's theme color. 
  _Until a color is picked by hand, the admin app icon takes the ready color
closest to the theme's color (its primary 500, compared in OKLCH with hue
counting double): an orange theme gives the orange icon, a pink one the pink
icon, the panel's own blue the stock blue. The page's app icon and manifest
links follow it, also when the theme changes, so the app installed from the
browser gets that color. A color picked by hand (the stock blue too) is kept
in the cookie and wins from then on; the page is told so (app_icon.chosen)._

* Fix(pwa): the App Color window opens a little slower. 

* Feat(pwa): App Color for the user page too, and logo tabs in the install guide. 
  _The user page's app icon can be drawn in any color as well: the same tiles
with the user logo on top (white, or a deep tone on a very light color). The
route, the cookie (hiddify_user_icon), the manifest's ?icon= and the page's
app icon link work as for the admin panel; the tab icon stays the stock one.
The user page gets window.__APP_ICON__ for its install guide.

In the admin install dialog the button is now "App Color" and its window
opens softly; the title is "Install the Panel as an App"; the device tabs
show only each system's logo, as vector drawings in their own colors, each on
a very pale tint of its own._

* Fix(pwa): the install dialog is in the middle of the screen on phones too. 
  _On phones the dialog was a sheet at the bottom of the screen. It is now
centered at every width, like on a computer._

* Feat(pwa): the install guide's scenes show the real app and end on the home screen. 
  _The drawings stood in for the app with a grey bar next to its icon, and the
phone scenes stopped on the install prompt. Now each install prompt shows the
app as the real one does: its icon, its name and, under it, this panel's
address. The iPhone sheet also has its "Open as Web App" switch. After "Add"
(iPhone) or "Install" (Android) the prompt closes and the home screen shows
the app's icon among the others, for the rest of the step; the computer
scene's app window carries the app's name._

* Feat(pwa): the install guide shows one step at a time. 
  _The guide listed all its steps under the animation and lit the current one,
which made the dialog too tall for small phones. Now only the step the scene
is showing is on screen: it comes up into one box as the step before it
leaves, and small marks under the box say which step of how many it is. The
box is as tall as the longest step, so nothing moves when the step changes.
With reduced motion the steps stay a plain list.

For small phones the dialog is tighter too: on phones each device tab names
the device only, on one line, and on short screens the scene, the icon and
the gaps shrink step by step. The whole guide shows without scrolling on a
375x548 screen; on 320x460 only the "do not show again" line needs a scroll._

* Feat(pwa): choose the admin app icon's color (PWA Color) 
  _A "PWA Color" button opens a small window with 25 ready colors (Apple's
system colors, colors between two of them, and dark tones such as black,
graphite and brown) and "your own color", with a picker and a hex field.
The button is under the icon in the install dialog and in a row of
My account > Settings; the icon next to it shows the choice at once.

- hutils/app_icon.py draws the icon in any color with Pillow, from grey-level
  light maps (static/images/app-icon-parts): the tile takes the color's ramp,
  the ring and the logo the color itself (darkened only while it is too light
  to read on the white hexagon). Black has its own measured tile colors.
- /<proxy_path>/app-icon/admin/<RRGGBB>/<name>.png serves it, open like the
  static icons and cached for a year (the URL names the color and the icon
  version).
- The choice is kept in a cookie for this browser. The page's
  apple-touch-icon and manifest links follow it, and the manifest names the
  color in its own URL (?icon=RRGGBB), because browsers fetch a manifest
  without cookies. The stock blue stays the plain files.
- The browser tab's icon never changes: it is always the stock one._

* Feat(pwa): the admin icon is the hexagon on a blue glass tile. 
  _The white glass hexagon (blue ring and logo) now sits on the blue glass tile
of the app icons, a little larger than before. The picture comes from a
2048 px render, so the edges and the logo stay sharp at every size.

- apple-touch 180 and 192 / 512: the hexagon takes about 78% of the tile
- maskable 512: about 68%, so a round launcher mask does not cut it
- the tab icons are the same tile, cut to its shape
- APP_ICON_VERSION 7, so browsers fetch the new pictures_

* Feat(pwa): hexagon admin icon (white glass, blue ring and logo) 
  _The admin panel's app icon, tab icon and install-guide icon are now the
Hiddify hexagon: a white glass hexagon in a blue ring with a blue logo.

- 192 / 512 and the tab icons: the hexagon on a transparent background
- apple-touch 180 and maskable 512: the hexagon on white, inside the area
  phones keep when they cut their own shape
- APP_ICON_VERSION 3, so browsers fetch the new pictures_

* Feat(pwa): the app icons as tab icons and in the install guide. 
  _- Tab icon (favicon): the admin panel, its sign-in page and the classic pages
  under the admin path show the admin icon; the user page and its classic
  pages show the user icon. New files favicon-{admin,user}-{32,256}.png: the
  app icon cut to its shape, without a margin or shadow.
- Install guide: the top of the dialog shows that icon as it is on a home
  screen, without the frame that was drawn around it, and the animated scenes
  draw the same picture.
- Icon URLs carry a version (hutils.flask.app_icon_url, APP_ICON_VERSION).
  Static images are served as immutable for a year, so a changed icon under
  the same URL never reached browsers that had already loaded it._

* Feat(pwa): separate app icons for the admin panel and the user page. 
  _The admin panel and the user page shared one installed-app icon. Each has
its own now, so both can sit side by side on one device: a slate-black glass
tile for the admin panel and the same tile in blue for the user page, with
the logo in flat white. The manifest and the apple-touch-icon links pick the
set by panel.

- apple-touch 180: a full square with the edge light drawn on the iOS icon
  outline (iOS cuts the shape out itself)
- 192 / 512: the same picture already cut out, with a margin and a soft shadow
- maskable 512: the body gradient only (launchers cut their own shape)_

* Merge pull request #227 from Hiddify-Official/fix/docs-links-fa-spelling. 
  _fix(docs): Help and setting guides on hiddify.com, Persian spelling_

* Fix(docs): point Help and setting guides to hiddify.com, one Persian spelling. 
  _- The admin menu Help link opened the old GitHub wiki, which is no longer
  kept up to date: it now opens the tutorials page on hiddify.com
  (/fa/manager/ for the Persian admin area).
- The guides linked from the Cloudflare API, domain fronting and domain
  settings pointed to the old hiddify-config wiki: they now open the same
  articles on hiddify.com, in every language.
- Persian: Cloudflare and Reality are spelled as on the website._

* Merge pull request #215 from Hiddify-Official/fix/pwa-status-bar. 
  _fix(admin_v2): run the topbar up behind the iOS status bar in the PWA_

* Fix(admin_v2): run the topbar up behind the iOS status bar in the installed app. 
  _The installed admin app (PWA) on iOS showed a plain strip above the topbar,
split from it by a line: the page had no viewport-fit=cover nor a
translucent status bar, so iOS painted its own bar there.

- The page draws under the status bar (viewport-fit=cover,
  black-translucent) and the topbar grows by the status bar's height plus
  20% (--safe-top), so its color reaches the top edge and its title sits
  below the band iOS 26 blurs there.
- In the installed app the topbar has a plain color under its gradient:
  iOS 26 paints the status bar from it instead of laying a blur.
- The topbar's light top edge is gone, so no line splits the two.
- The sidebar, page padding and settings' sticky nav move down by
  --safe-top. Browsers without a notch see no change._

* Merge pull request #216 from Hiddify-Official/fix/pwa-edge-swipe-menu. 
  _fix(admin_v2): edge swipe in the phone PWA opens the menu, never back_

* Fix(admin_v2): in the installed app on a phone, back opens the menu. 
  _Android's back gesture (a swipe from the screen's edge) never reaches the page,
only the history step that follows. In the installed app (PWA) on a phone, a
guard history entry with the same URL now sits on top of every page: "back"
only steps off it, the step is kept from the router, the menu opens and the
guard goes back on top. A normal browser tab is unchanged._

* Fix(admin_v2): edge swipe on phones always opens the menu, never goes back. 
  _On phones (PWA included), a touch on either edge of the screen is cancelled at
touchstart so iOS can no longer read it as the swipe-back (or forward) gesture;
a tap there is replayed as a click. A swipe from the start edge now opens the
menu whatever it starts on (a field, a slider, a sideways-scrolling row), unless
a dialog or drawer is open._

* Merge pull request #217 from Hiddify-Official/fix/menu-icons-inbox-qr. 
  _feat(admin_v2): colour and animate the Inbox and QR Code menu icons_

* Feat(admin_v2): colour and animate the Inbox and QR Code menu icons. 

* Merge pull request #218 from Hiddify-Official/feat/menu-active-icon-motion. 
  _feat(admin_v2): animate the current page's menu icon on touch screens_

* Feat(admin_v2): on touch screens, animate the current page's icon in the side menu. 

* Fix(auth): keep account passwords as salted scrypt hashes. 
  _Admin and user passwords were stored and compared as typed. Now only a
salted scrypt hash is kept (hiddifypanel.passwords), and every sign-in path
checks the password against it.

- Assigning a password stores its hash; "" still means no password.
- Link + password, alias, basic auth and the current-password check use
  check_password (constant time). A correct check is remembered for a few
  minutes in memory, keyed by the stored hash, for API clients that send
  their password on each request.
- Admins keep a password_strong flag (an alias needs a strong password).
- Migration _v208 widens the column and hashes the passwords kept as typed
  (users' with a lighter scrypt, raised at their next sign-in). One kept as
  typed that comes back later, e.g. from an old backup, is hashed at its
  next sign-in._

* Merge branch 'dev' of github.com:hiddify/hiddifypanel into dev. 
  _# Conflicts:
#	hiddifypanel/admin_v2/src/features/inbox/views/InboxView.vue
#	hiddifypanel/panel/init_db.py
#	hiddifypanel/translations.i18n/en.json_

* Merge pull request #213 from Hiddify-Official/fix/inbox-free-test-card. 
  _feat(inbox): several free test packages with private links_

* Feat(inbox): name each free test package. 
  _A Name field in Add Package and Edit Package (one line, up to 40
characters). The card shows the name instead of "Free Test"; the bot
still calls every package Free test, so the admin's own names stay in
the panel._

* Feat(admin_v2): show how each free test package is given on its card. 
  _A chip beside FREE: Manual (amber) or Automatic (green), the colours of
the choice in the package dialog._

* Style(admin_v2): violet icon for private free test packages. 

* Feat(inbox): private links for the packages that are not the default. 
  _Everyone in the bot, and the public link, still get the default package.
Each other package is private: it has its own link (Copy, QR Code,
Telegram on its card) that the admin gives to whom it chooses, and only
that link offers it. The private part of the link is a keyed hash, so the
public link does not lead to the private ones; an unknown one falls back
to the default package. A request waiting keeps the package it asked for._

* Style(admin_v2): gold default package card, coloured live gift icons. 
  _With several packages, the default one's card is a warm gold with a gold
icon that glows; the others keep a coloured icon instead of a grey one.
The icons float softly and the gift rocks now and then (off with reduced
motion)._

* Feat(inbox): several free test packages, the default one offered in the bot. 
  _An admin can keep several free test packages and pick the default one: the
bot and the link offer only the default; the others wait until made the
default. A person still gets one free test in total.

- free_test: the admin's packages are stored as {packages, default} in
  free_package (a single package stored before becomes the only one, and
  the default). A request keeps the id of the package it asked for, and
  approving it later gives that package while it exists.
- Conversation.free_package_id, added by migration _v206.
- Inbox: with one package the page is as before (plus Add Package). With
  several, each package has its own card (Default badge, Make Default,
  Delete) and its conversations in a drawer under it: a live handle that
  opens on a tap or when pulled down, the drawer following the finger._

* Feat(admin_v2): delete the free test package, clearer inbox card. 
  _- Delete Package: turns the admin's own package off and back to the
  defaults, after a confirmation. Shown only for a package of their own.
- The link actions (Copy, QR Code, Telegram) get labels, in their own row.
- Outlines that show on the frosted Caddy and Liquid themes.
- Title case for the inbox's titles and buttons (Edit Package, Copy Link…)._

* Style(admin_v2): give each free test approval mode its own soft colour. 
  _The chosen mode was always a light blue; now "You approve each request"
is a soft amber and "Given automatically" a soft green._

* Style(admin_v2): sit the free test bow on the preview box's corner. 
  _The bow now sits on the top end corner and reaches past the box's edges;
only the ribbon under it stays clipped to the box._

* Style(admin_v2): redraw the free test bow as a satin bow on a diagonal ribbon. 
  _Two loops (up-left, right), two V-cut tails (left, down) and a thick
gathered knot with folds, on a wide ribbon that crosses the box's top end
corner. The tails sway softly and the loops breathe._

* Style(admin_v2): move the free test bow toward the corner, thicken its knot. 

* Style(admin_v2): tie a satin ribbon and bow across the free test preview's corner. 
  _A red satin ribbon now crosses the gift box's top end corner at 45 degrees,
with a two-loop bow on it: the tails sway and the loops breathe softly
(still with reduced motion)._

* Style(admin_v2): hang swaying tails from a tilted bow on the free test preview. 
  _The ribbon band goes; the red bow now sits tilted on the box's top end
corner, and its two tails hang down and sway softly, each at its own pace
(still with reduced motion)._

* Style(admin_v2): tie a red bow on the free test preview. 
  _The gift box preview gets a red ribbon down its end side and a red bow on
its top end corner. "Free test" becomes "Free Test" in the preview and
in the bot's matching titles._

* Style(admin_v2): make the free test preview a gift box. 
  _- Title-case the dialog title and the switch label.
- Give MB and GB their own soft colours in the unit picker.
- Draw the bot preview as a gift box (rose tint, ribbon, bow) with a
  coloured gift icon that shakes now and then (off with reduced motion)._

* Style(admin_v2): give the free test duration and data steppers the same width. 
  _The MB/GB picker sat beside the data stepper and shrank it next to the
duration one. It is now a small iOS-style segmented control in the Data
label row, and the two fields share the row in equal columns._

* Fix(admin_v2): draw the number stepper's border in every theme. 
  _The stepper took its colours from the --p-inputtext-* tokens, which PrimeVue
defines only after an InputText was mounted. On a page without one (the free
test dialog in the inbox) the box and its dividers had no colour and vanished
in light themes. It now uses the global --p-form-field-* tokens._

* Fix(admin_v2): stack the free test duration and data fields on phones. 
  _The two fields stayed side by side on narrow screens, squeezing the data
stepper next to the MB/GB picker. They now share a row only when the
dialog is wide enough, and the unit picker wraps under the stepper on
very small screens._

* Merge pull request #208 from Hiddify-Official/feat/more-languages-v2. 
  _feat(i18n): 22 more panel languages_

* Feat(i18n): translate the admin Telegram message texts in the added languages. 
  _The texts of "message an admin over Telegram" and the "admins" audience of the
broadcast were added to the panel after the new languages were translated.
They are translated in the 22 added languages (the French ones are the
upstream strings)._

* Fix(i18n): keep "Manager" in the menu and use the informal tu in Italian. 
  _- The first menu group is "Manager" (like the HiddifyManager name in the top
  bar), so it is no longer translated in the added languages.
- Italian now uses the informal "tu", as the popular Italian apps and VPN
  clients do, instead of a mix of Lei and impersonal forms._

* Feat(i18n): translate the new Inbox and free-test texts in all added languages. 
  _The Inbox page, the free test package of the Telegram bot and a few proxy
and setting texts were added to the panel after the new languages were
translated. They are now translated in the 22 added languages (150 texts
each). "Hiddify" and technical names stay as they are._

* Feat(i18n): Italian panel language. 
  _Adds Italian (it) for the admin panel and the Lang list:
translations.i18n/it.json, Lang.it, its name and flag in the language
lists. "Hiddify" and technical names stay as they are; placeholders and
HTML are kept._

* Feat(i18n): Dutch panel language. 
  _Adds Dutch (nl) for the admin panel and the Lang list:
translations.i18n/nl.json, Lang.nl, its name and flag in the language
lists. "Hiddify" and technical names stay as they are; placeholders and
HTML are kept._

* Feat(i18n): French panel language. 
  _Adds French (fr) for the admin panel and the Lang list:
translations.i18n/fr.json, Lang.fr, its name and flag in the language
lists. "Hiddify" and technical names stay as they are; placeholders and
HTML are kept._

* Feat(i18n): German panel language. 
  _Adds German (de) for the admin panel and the Lang list:
translations.i18n/de.json, Lang.de, its name and flag in the language
lists. "Hiddify" and technical names stay as they are; placeholders and
HTML are kept._

* Feat(i18n): Hindi panel language. 
  _Adds Hindi (hi, Devanagari) for the admin panel and the Lang list:
translations.i18n/hi.json, Lang.hi, its name and flag in the language
lists. "Hiddify" and technical names stay as they are; placeholders and
HTML are kept._

* Feat(i18n): Ukrainian panel language. 
  _Adds Ukrainian (uk) for the admin panel and the Lang list:
translations.i18n/uk.json, Lang.uk, its name and flag in the language
lists. "Hiddify" and technical names stay as they are; placeholders and
HTML are kept._

* Feat(i18n): Armenian panel language. 
  _Adds Armenian (hy) for the admin panel and the Lang list:
translations.i18n/hy.json, Lang.hy, its name and flag in the language
lists. "Hiddify" and technical names stay as they are; placeholders and
HTML are kept._

* Feat(i18n): Tajik panel language. 
  _Adds Tajik (tg, Cyrillic) for the admin panel and the Lang list:
translations.i18n/tg.json, Lang.tg, its name and flag in the language
lists. "Hiddify" and technical names stay as they are; placeholders and
HTML are kept._

* Feat(i18n): Kyrgyz panel language. 
  _Adds Kyrgyz (ky, Cyrillic) for the admin panel and the Lang list:
translations.i18n/ky.json, Lang.ky, its name and flag in the language
lists. "Hiddify" and technical names stay as they are; placeholders and
HTML are kept._

* Feat(i18n): Kazakh panel language. 
  _Adds Kazakh (kk, Cyrillic) for the admin panel and the Lang list:
translations.i18n/kk.json, Lang.kk, its name and flag in the language
lists. "Hiddify" and technical names stay as they are; placeholders and
HTML are kept._

* Feat(i18n): Azerbaijani panel language. 
  _Adds Azerbaijani (az) for the admin panel and the Lang list:
translations.i18n/az.json, Lang.az, its name and flag in the language
lists. "Hiddify" and technical names stay as they are; placeholders and
HTML are kept._

* Feat(i18n): Uzbek panel language. 
  _Adds Uzbek (uz, Latin script) for the admin panel and the Lang list:
translations.i18n/uz.json, Lang.uz, its name and flag in the language
lists. "Hiddify" and technical names stay as they are; placeholders and
HTML are kept._

* Feat(i18n): Turkish panel language. 
  _Adds Turkish (tr) for the admin panel and the Lang list:
translations.i18n/tr.json, Lang.tr, its name and flag in the language
lists. "Hiddify" and technical names stay as they are; placeholders and
HTML are kept._

* Feat(i18n): Bengali panel language. 
  _Adds Bengali (bn) for the admin panel and the Lang list:
translations.i18n/bn.json, Lang.bn, its name and flag in the language
lists. "Hiddify" and technical names stay as they are; placeholders and
HTML are kept._

* Feat(i18n): Pashto panel language. 
  _Adds Pashto (ps, right to left) for the admin panel and the Lang list:
translations.i18n/ps.json, Lang.ps, its name and flag in the language
lists. "Hiddify" and technical names stay as they are; placeholders and
HTML are kept._

* Feat(i18n): Urdu panel language. 
  _Adds Urdu (ur, right to left) for the admin panel and the Lang list:
translations.i18n/ur.json, Lang.ur, its name and flag in the language
lists. "Hiddify" and technical names stay as they are; placeholders and
HTML are kept._

* Feat(i18n): Arabic panel language. 
  _Adds Arabic (ar, right to left) for the admin panel and the Lang list:
translations.i18n/ar.json, Lang.ar, its name and flag in the language
lists. "Hiddify" and technical names stay as they are; placeholders and
HTML are kept._

* Feat(i18n): Amharic panel language. 
  _Adds Amharic (am, Ge'ez script) for the admin panel and the Lang list:
translations.i18n/am.json, Lang.am, its name and flag in the language
lists. "Hiddify" and technical names stay as they are; placeholders and
HTML are kept._

* Feat(i18n): Spanish panel language. 
  _Adds Spanish (es, neutral Latin American) for the admin panel and the
Lang list: translations.i18n/es.json, Lang.es, its name and flag in the
language lists. "Hiddify" and technical names stay as they are;
placeholders and HTML are kept._

* Feat(i18n): Belarusian panel language. 
  _Adds Belarusian (be, Cyrillic) for the admin panel and the Lang list:
translations.i18n/be.json, Lang.be, its name and flag in the language
lists. "Hiddify" and technical names stay as they are; placeholders and
HTML are kept._

* Feat(i18n): Turkmen panel language. 
  _Adds Turkmen (tk, Latin script) for the admin panel and the Lang list:
translations.i18n/tk.json, Lang.tk, its name and flag in the language
lists. "Hiddify" and technical names stay as they are; placeholders and
HTML are kept._

* Feat(i18n): Korean panel language. 
  _Adds Korean (ko) for the admin panel (admin_v2, settings, the older
server-side messages) and the Lang list. "Hiddify" and technical names
(VLESS, Reality, …) stay as they are; placeholders and HTML are kept.

- translations.i18n/ko.json: the admin UI, settings and server-side
  messages. Texts that are only a code identifier (uri.password) have
  no entry: the panel falls back to English per key.
- Lang.ko, its name and flag in the language lists (admin_v2, settings
  language choices).
- init_db: _v204 expands the accounts' `lang` ENUM columns. Those two
  columns were not in `enum_columns`, so a language added to Lang never
  reached an existing database and saving it as an account's language
  failed ("Data truncated")._

* Refactor(i18n): one list of right-to-left languages. 
  _Right-to-left was decided by `== 'fa'` in several places (the legacy
templates) or by ['fa', 'ar'] (admin_v2), so a new right-to-left
language would have been laid out left to right.

- models.config_enum.RTL_LANGS is the list (fa, ar, ur, ps); the
  templates ask `is_rtl()` instead of comparing with 'fa'.
- admin_v2: isRtlLanguage() in shared/utils/languages.ts, used by the
  document direction, Quick setup and the config tester.

No language is added yet; behaviour is unchanged for the existing ones._

* Merge pull request #210 from Hiddify-Official/fix/pwa-input-zoom. 
  _fix: stop iOS focus zoom in the installed admin and user panels (PWA)_

* Fix(user): stop the iOS focus zoom in the installed user panel (PWA) 

* Fix(admin): stop the iOS focus zoom on every admin page of the installed app. 
  _The served admin_v2 page, the admin login and the legacy Flask-Admin pages
each have their own <head>; add the PWA-only maximum-scale=1 to all of them._

* Fix(admin_v2): stop iOS zooming into focused fields in the installed app (PWA) 

* Feat(auth): sign in to the panel with a passkey. 
  _Admins can sign in with a passkey (fingerprint, face or screen lock) instead
of a password, on every domain of the panel.

- WebAuthn checked in-house with `cryptography` (ES256, EdDSA, RS256; user
  verification required, signature counter checked, one-time challenges).
- One passkey per domain: the sign-in page asks for it by itself when this
  browser has one, and the password form stays as the fallback. An IP gets
  none (browsers only allow passkeys on domain names).
- After a password sign-in, and once on a domain without my passkey, the
  dashboard offers to add one, named after the device.
- My account adds it here, then on the panel's other domains (the sub-link
  domains when there are any) in a frame of each domain's own page, one after
  the other. Each step works with a one-time token kept hashed in Redis, can
  only be framed by the page that asked for it, and signs nobody in.
- Migration _v205 adds the admin_passkey table._

* Feat(inbox): send messages from the inbox. 
  _The Send Message page is merged into Inbox: a Send message button opens the
same composer (everyone, a group or chosen users) in a window. Old /message
links, with their user ids, open the inbox with the window open._

* Merge pull request #209 from Hiddify-Official/fix/qr-plain-size. 
  _fix(admin): plain QR preview no longer fills the page on phones_

* Fix(admin): plain QR preview no longer fills the page on phones. 
  _qrcode sets the canvas's CSS size to its pixel size (preview size x
devicePixelRatio), overriding the 240px preview: 720px tall on a 3x
phone, 480px on a 2x desktop screen. Reset it after drawing._

* Merge pull request #211 from Hiddify-Official/feat/admin-telegram-id. 
  _feat(admins): set an admin's Telegram ID and message admins_

* Feat(admins): message an admin over Telegram from the admins list. 
  _The Telegram chip of an admin now looks like the users page's one and opens
the send-message dialog for that admin. The broadcast API takes
kind=admins: the selected ids are the actor's own sub-admins (or itself)
with a Telegram ID, and the message is sent without a usage report._

* Feat(admins): set an admin's Telegram ID and show it in the admins list. 
  _The admins API now returns and saves telegram_id (validated, one admin per
Telegram account, null clears it). The admin form has the field at the end
of Advanced, like the user form, and admins that have one get a Telegram
chip in the list. The bot already uses it for admin notifications._

* Merge pull request #200 from Hiddify-Official/feat/version-commit. 
  _feat(admin): show the dev version and commit next to DEV_

* Feat(admin): show the dev version and commit next to DEV. 
  _A development panel showed only "DEV" in the top bar, so it was not
clear which code it runs. It now shows "DEV <version> · <short commit>":
the version is the manager's get_commit_version text for that commit
(MM-DDTHH:MM of its commit date in UTC, what the dev update check
compares). Read from hiddifypanel/COMMIT (written by the manager
installer) or, failing that, from the panel's own git checkout. The
label keeps Latin digits in Persian._

* Merge pull request #202 from Hiddify-Official/fix/backup-texts. 
  _fix(admin): title-case the backup page texts_

* Fix(admin): title-case the backup page texts. 

* Merge pull request #203 from Hiddify-Official/feat/admin-permission-colors. 
  _feat(admin): each permission has its own colour in the admin dialog_

* Feat(admin): each permission has its own colour in the admin dialog. 
  _The icon is grey while the permission is off and takes its colour when on;
the summary chips use the same colours._

* Merge pull request #204 from Hiddify-Official/fix/qr-tool-size. 
  _fix(qr-tool): the QR preview never grows past 240px or the screen_

* Fix(qr-tool): the QR preview never grows past 240px or the screen width. 
  _Its size was only in the page's stylesheet: when that file did not load,
the canvas showed at its pixel size (about 630px on a phone), wider than
the screen, and the page clips sideways overflow so it could not be
scrolled or zoomed back. The size is now set on the canvas itself._

* Merge pull request #205 from Hiddify-Official/feat/outbound-option-icons. 
  _feat(admin): coloured vector icons for the default outbound choices_

* Fix(admin): default outbound list shows only the name, "Turned Off" in title case. 
  _The icon already tells the mode, so the small mode label next to each name is gone._

* Feat(admin): coloured vector icons for the default outbound choices. 
  _Each outbound mode has its own SVG icon and colour (Automatic: sparkles,
Direct: arrow, Block: no-entry, WARP: cloud, Socks, Tor, Psiphon, hiddify-core,
Xray) in the admin dialog's and My Account's default outbound picker, in the
list and on the chosen value. A turned-off outbound's icon is grey._

* Merge pull request #206 from Hiddify-Official/fix/config-target-icons. 
  _feat(admin): icons for the additional-config formats_

* Fix(admin): use the official Xray star for the Xray format. 

* Feat(admin): icons for the additional-config formats, labels in title case. 
  _Each format in the additional-configs picker gets a vector mark (the
Hiddify logo, the Xray X, a link, layers for Auto, the Clash cat), in
the list and in the chosen value._

* Merge pull request #207 from Hiddify-Official/feat/free-test-package. 
  _feat(bot): free test package per admin with an inbox_

* Fix(bot): do not show the admin's name to people asking for the free test. 
  _The offer no longer says whose it is, and an admin's answer arrives as "Support".
The name stays in the panel and in the admin's own bot screens._

* Feat(bot): free test package per admin, with an inbox for requests and messages. 
  _Each admin has a link to the Telegram bot (/start free_<code>; the code is a keyed
hash of the admin's uuid, the same after every restart). Whoever opens it sees the
admin's package (for example 7 days, 500 MB, tagged FREE) and asks for it:

- automatic approval gives the account at once, to a Telegram account that never
  had a free test or an account on this panel;
- otherwise the request waits in the admin's inbox until it is approved or declined.

The account is created under that admin, tagged "free" and linked to the chat. A
second free test always needs the admin.

The package is the admin's own when it has the new modify_free_package capability,
else the nearest parent's. Admins get the capability on upgrade; agents use their
parent's package until it is granted.

Everything a non-admin writes to the bot is kept in the new message table and shown
in the new Inbox page of Admin V2, where the admin answers, approves or declines;
the same can be done from Telegram._

* Fix(usage): keep node usage reports in the database and apply each once. 
  _- the node keeps the report in flight in usage_batch_items and resends it
  unchanged until the parent answers; new usage waits in unsynced_usages
- the parent records the last applied report per node in
  applied_usage_batches, in the same transaction as the usage
- replace the per-user committing add_usage_json call with one bulk update
- update the cores and send messages after the commit; failures there are
  logged and do not fail a saved report
- keep the parent's own usage in unsynced_usages when saving fails
- stop renewing the usage lock after 15 minutes
- limit batch_id to 64 characters; migration _v203 creates the tables_

* Fix(usage): apply a node's usage report to the parent only once. 
  _A child node reports its users' traffic to the parent with PUT
/api/v2/parent/usage/. The parent adds the bytes to user.current_usage (the
add_usage_json procedure) and commits, and only then builds and sends its
answer. The report had no identity and the parent never checked for repeats
(request_time was never read).

What went wrong:
- If anything failed after the parent had applied the report (a slow or
  oversized answer, a 5xx, a proxy or CDN cutting the connection, an answer that
  did not parse), the node treated the whole report as failed and kept it in
  unsynced_usages.
- The next report then merged that old usage with the new one and sent it again.
  The parent added it again, and again every minute while syncs kept failing.
  last_users_sync only moves on success, so the parent's answer (every user
  changed since that time) kept growing, which made further failures more likely.
- The HTTP client also resends the same PUT itself: up to 5 times on 502/503/52x,
  up to 3 times on connection errors, and on the next address (direct, relay,
  CDN) when one looks unreachable, each of which can be applied again.

The result is user traffic that grows by the same bytes every minute, which shows
up as gigabytes used by a user who connected twice briefly.

How this fixes it:
- A report is one batch with an id (UsageInputOutputSchema.batch_id). The node
  stores the batch in flight in Redis and resends exactly that batch, unchanged,
  until the parent answers; new usage meanwhile collects in unsynced_usages for
  the next batch instead of being merged into one that may already be applied.
  After a successful answer the batch is dropped; unsynced_usages is no longer
  cleared wholesale, because it may hold usage for the next batch.
- The parent remembers the last applied batch id per node and, under the usage
  lock, skips a batch it already applied (it still answers normally, so the node
  gets its users and moves on). The id is marked after the usage was committed.
- batch_id is optional. An older node sends none and is treated as before, an
  older parent ignores the extra field, so mixed versions keep working (without
  the protection).

Logic lives in panel/usage_batch.py, with tests in tests/test_usage_batch.py._

* Fix(usage): keep the usage lock alive while it runs and release only your own. 
  _The usage update runs under a Redis lock ("lock-update-local-usage") that was set
with a fixed 60 second TTL and released with a plain DEL. A node's report to the
parent can take much longer than that: the client waits up to 90 seconds, and
retries on gateway errors and on other addresses make it longer still.

What went wrong:
- When the lock expired during a slow run, the next scheduler tick (or another
  worker; every granian worker has the scheduler) took the lock and started a
  second run while the first was still in progress. On a node both runs read the
  same unsent usage and sent it to the parent.
- When the first run then finished, its DEL removed the lock the second run was
  holding, letting a third run start on top of it.

How this fixes it:
- The lock value is now a random token owned by the run that took it.
- A small daemon thread renews the TTL every LOCK_TTL / 3 seconds while the
  locked function runs, so the lock only expires when the process died.
- The lock is released with a compare-and-delete Lua script, so a run can only
  delete its own lock.

The TTL stays 60 seconds, so a crashed process still frees the lock within a
minute._

* Merge branch 'dev' of github.com:hiddify/hiddifypanel into dev. 
  _Config health: the automatic checks being opt-in and the dashboard's Disable failing / Restore work together; the
API returns both `enabled` and `dead` / `disabled`.

Migrations: dev already has _v200 (built-in proxy names, str_config.value as TEXT), so the local ones move above it:
_v201 config_health_enable, _v202 warp_tos_accepted._

* Merge pull request #189 from Hiddify-Official/feat/pwa-new-icon. 
  _feat(pwa): new app icon for the installed panel and install guide_

* Feat(pwa): new app icon for the installed panel and its install guide. 
  _The installed app (phone home screen, computer) and the install guide use the
new "Hi" icon instead of hiddify-dark.png:
- manifest: 192 and 512 icons with rounded corners ("any") and an edge-to-edge
  512 one ("maskable") for the phone to cut to its own shape
- apple-touch-icon (180x180) on the admin and user pages; the guide's header
  shows it
- the guide's animation draws the same icon where it shows the app_

* Merge pull request #190 from Hiddify-Official/feat/proxy-name-casing. 
  _feat(proxy): built-in proxy names spelled like their protocols_

* Merge branch 'dev' into feat/proxy-name-casing. 

* Merge pull request #191 from Hiddify-Official/feat/settings-nav-live-icon. 
  _feat(settings): live icon of the current section in the phone chip bar_

* Feat(settings): live icon of the section on screen in the phone chip bar. 
  _On phones the Settings categories are a chip bar with no mouse, so the icons
never played their hover motion and the bar did not follow the page: scrolled
down to TUIC, the bar still showed its first chips.

- _icon-motion.scss: below 992px the active chip's icon plays its own motion
  (TUIC's plane flies, the gear turns, …), respecting reduced motion
- SettingsView: the chip bar scrolls sideways to keep the active chip in view
  (by rectangles, so the same in RTL; the page itself is not scrolled)_

* Merge pull request #193 from Hiddify-Official/feat/outbounds-touch-drag. 
  _feat(outbounds): drag handle on phones instead of the up/down buttons_

* Feat(outbounds): drag handle on phones instead of the up/down buttons. 
  _On phones the outbound rows had ↑/↓ buttons and no handle. The handle is now
shown there too (a larger touch target, above the number) and drives the
same smooth drag with a finger: the row lifts and follows it, the others
slide out of its way, and the page does not scroll while dragging. The ↑/↓
buttons are hidden on phones; desktop keeps both._

* Feat(outbounds): smooth, animated drag to reorder. 
  _Dragging an outbound by its handle used the browser's drag and drop: a faded
ghost, the other rows stood still and one line marked the drop place (above
the target even when the row went below it).

The handle now drives a pointer drag (mouse, pen or touch): the row lifts and
follows the pointer, the rows it passes slide out of its way, its number shows
the place it will take and an arrow which way it goes; on release it settles
into place and the order is saved, Escape puts it back. Near the window edge
the page scrolls. Rows move by transform only; the real order switches once,
with transitions off. The row entrance animation no longer holds its end
state, which overrode those transforms. Reduced motion is respected._

* Merge pull request #194 from Hiddify-Official/feat/scanner-operator-logo. 
  _feat(scanner): operator logos, Chinese and Russian operators_

* Feat(network): detect Chinese and Russian operators, with their logos. 
  _The panel only named Iranian operators; any other network was "unknown", so
the Scanner card showed no logo and the CDN IP field could not name them.

- maxmind: the main backbone ASes of China Telecom (CTC), China Unicom (CUC),
  China Mobile (CMC, with TieTong), China Broadnet (CBN), CERNET (CER),
  Rostelecom (RTK), MTS, MegaFon (MGF), Beeline (BLN), T2/Tele2 (T2R),
  ER-Telecom/Dom.ru (ERT) and TTK; any other AS by its registered organisation
  name, only for an address in that country (China Telecom alone has hundreds
  of provincial ASes; the same names abroad are other companies)
- the lookup cache gets its own namespace and a one-week expiry: answers
  cached for good before this would else stay "unknown"
- names in en/fa, local names in zh and ru; the admin's operator list
  (CDN IP field) has the new codes
- the 12 logos (Commons and Wikipedia vectors, CERNET's site, Broadnet's
  emblem cut from a Commons photo) with their sources in CREDITS.md

Checked against the panel's GeoLite2-ASN data: every China Telecom, Unicom,
Mobile, CERNET, Broadnet, Rostelecom, MTS, MegaFon, Beeline, T2, ER-Telecom
and TTK AS in China/Russia is named; MTS Bank, Toyota, Tele2 Sweden, MTS
Belarus, China Mobile Hong Kong and the Iranian operators are unchanged._

* Feat(scanner): the detected operator's logo on the network card. 
  _The Scanner's network card showed the same wifi icon for every operator. When
the panel recognises the operator, the card now shows its colour logo, for
all 15 operators the panel names: Hamrah-e Aval (MCI), Irancell (on the MTN
yellow), Rightel, Mokhaberat (TCI), Zirsakht (ITC), ParsOnline, Shatel,
Mobinnet, Asiatech, HiWEB, Respina, Afranet, Andishe Sabz, Pishgaman and
Zitel. Each logo is a 192x192 tile with its own background; an unknown
network or a VPN keeps the icon.

Sources (Wikimedia Commons, Wikipedia, the operators' own sites or their
Internet Archive copies), licenses and authors are in
assets/operators/CREDITS.md._

* Merge pull request #195 from Hiddify-Official/feat/mobile-menu-swipe. 
  _feat(admin): drag and swipe the phone menu open and closed_

* Feat(admin): drag the phone menu with a finger, swipe from the side to open it. 
  _On phones the menu only opened and closed with a tap on its tab, and a
sideways swipe from the left went back a page.

- The tab can be dragged: the menu slides with the finger (the mask dims with
  it), and on release opens or closes by how far it went or how fast it was
  flicked. A tap still toggles it.
- A sideways swipe starting on the start third of the page (the right in RTL)
  opens the menu the same way; a swipe back on the open menu or its mask
  closes it. A mostly vertical swipe stays a scroll; a swipe starting on a
  field, a slider, a drag handle or a row that can scroll sideways is left to
  it.
- overscroll-behavior-x: none on phones, so the browser's own sideways swipe
  (back/forward) does not fight it. The system edge-swipe of iOS cannot be
  taken over by a page._

* Merge pull request #199 from Dv2Corn/fix/str-config-text. 
  _fix(settings): settings longer than 3072 characters save on MariaDB_

* Fix(settings): settings longer than 3072 characters save on MariaDB. 
  _str_config.value was VARCHAR(3072). In strict mode (the default) MariaDB
rejects a longer value with error 1406 "Data too long for column value",
so saving failed with a 500: the spare REALITY SNIs after a scan (up to
300 names, about 10 KB) and a Full support text over 3072 characters (the
form allows 8192). SQLite does not enforce the length.

The column becomes TEXT in the model (new installs) and _v200 alters it on
existing databases with alter_column(), as _v156 did for user.extra_params.
_v199 is left to an open pull request._

* Merge pull request #196 from Hiddify-Official/fix/text-decoders-mobile. 
  _fix(utils): Text Decoders fits a phone; Latin digits in its fields_

* Fix(utils): Text Decoders fits a phone; links and fields keep Latin digits. 
  _On a phone the decoded link ran off the screen: a <fieldset> is as wide as
its widest content by default (here the long link name in its legend), and
PrimeVue's fieldset content is a grid item with the same default, so every
field, the parameter rows and their delete buttons went past the edge. In
Persian the technical values also showed Persian digits (port ۴۴۳, "%۲F" in
links) and right-to-left order (path "api/v1/stream/").

- SublinkEditor: min-width 0 on the fieldset and its content; a long link
  name is cut with "…" (from its own start in RTL); a narrower parameter
  name column on phones
- the fields (protocol, server, port, user, password, method, path,
  parameters) are LTR with Latin digits; the name follows its own text
- the link, Base64/URL and JSON boxes get a monospace font with Latin
  digits (PrimeVue's font rule had overridden the font-mono class)

The editor is also the Config Tester's subscription viewer, fixed with it._

* Merge pull request #197 from Hiddify-Official/feat/liquid-glass-theme. 
  _feat(admin): Liquid Glass theme with adjustable glass strength_

* Feat(admin): Liquid Glass theme, an iOS-like design with a glass strength. 
  _A third theme next to Hiddify and Smart Caddy, in the topbar's appearance
menu. Like the others it works in light and dark and is kept per browser;
it takes one of the Smart Caddy colors.

- layout.ts: theme 'liquid' (html.theme-liquid), the shared html.theme-glass
  of both glass themes, and the glass strength (admin_v2_glass, 0…100) as one
  CSS variable, --lg-strength. A change of theme, mode or color cross-fades
  (view transitions; not with reduced motion).
- _theme-liquid.scss, all under html.theme-liquid: one strength drives the
  see-through, blur, rim and depth of three levels: cards and the side menu
  (most glass), bars over content (denser), floating windows (dialogs,
  popovers, dropdowns, toasts: 86-98% opaque at any strength, and the page
  behind a dialog is blurred and dimmed, so text never mixes). Text, icons
  and controls are never see-through. Without backdrop-filter every surface
  is nearly solid.
- iOS design through PrimeVue's tokens, so every page follows: capsule
  fields, selects and buttons (soft rounded rectangle for multi-line
  fields), round checkboxes, iOS switches, segmented-control tabs, rounded
  dropdowns, menus, tables, tags, messages; the logo on a tile of the color.
- The background: slow waves of the color on two fixed layers (transform
  only); their colors are registered @property values, so a new color flows
  over. Still with prefers-reduced-motion.
- Appearance menu: the three themes as tiles with a preview, the colors for
  the glass themes, and an iOS volume-like "Glass" slider (left: most glass,
  right: most solid) with its percentage, live and kept.
- The floating parts that take a solid surface under Smart Caddy (chart and
  domain tips, node popovers, the menu tab) now key on theme-glass, and the
  color palettes also apply to Liquid Glass: Smart Caddy itself unchanged._

* Merge pull request #198 from Hiddify-Official/feat/footer-social-links. 
  _feat(admin): footer wordmark with Hiddify's website and channels_

* Feat(admin): footer logo with Hiddify's website and channels. 
  _The footer only showed the text "HiddifyManager". It is now a wordmark
("Hiddify" strong, "Manager" in the color; a translated name stays whole);
under the mouse a light sweeps across it from left to right (not while its
window is open). A click opens a small window above it with Hiddify's
website, GitHub, X, Telegram, YouTube and Instagram as round tiles in their
brand colors; each opens in a new tab (rel="noopener noreferrer"). The
channel under the mouse, and only it, comes alive: the globe turns, the cat
waves, the X spins, the plane flies off and back, the play button beats, the
camera flashes. The window closes on a link, a click outside or Escape (focus
back on the name); light, dark, RTL, phones and reduced motion.

The brand marks are inline SVG paths from Simple Icons 13.21.0 (CC0-1.0) in
shared/utils/brand-icons.ts: sharp at any size, no image files._

* Feat(proxy): built-in proxy names spelled like their protocols. 
  _Built-in proxy names are what users' apps show for each config, but they kept
the lowercase catalog words ("xhttp vless TLS H1") while the panel writes the
protocols as "VLess", "XHTTP", "gRPC"... Their words now take the same
spelling: "XHTTP VLess TLS H1", "gRPC VMess HC", "Hysteria 2 QUIC HC".

- preset_slots: preset_display_name spells the words; preset_tag_name keeps
  the original spelling, which the hiddify-core slugs and the DNS gateway
  server tags are still made from (no slug or tag changes)
- _v199 runs the preset sync, so existing servers rename their built-in
  proxies (a name an admin typed is kept)
- admin_v2: proxy names are shown as written, emoji included (📤 📥), as the
  users' apps show them, instead of as panel icons_

* Merge pull request #188 from Hiddify-Official/feat/health-disable-failing. 
  _feat(dashboard): Config Health turns off configs failing in both apps_

* Feat(dashboard): Config Health turns off configs that fail in both apps. 
  _Next to "Check now", two small buttons:
- Disable failing: after a confirmation that lists them, turns off the
  custom proxies whose every config failed both as the Xray apps and as the
  Hiddify app get them, in the last check. A proxy with one working config
  in either app stays on, and nothing is offered when an app could not be
  tested. The count is on the button; the Apply notice follows.
- Restore: turns them back on.
On phones both show only their icon and count.

Each check now also keeps, per app, every custom proxy's status (down /
partial / up, from config_tester_proxies.health over all tested configs, not
the shortened failed list). GET config-health/ adds `dead`, `dead_known` and
`disabled`; POST config-health/disable/ and config-health/restore/ reuse the
config tester's disable/restore and its record, so either page's Restore
brings back what either turned off._

* Merge pull request #187 from Hiddify-Official/feat/menu-active-box. 
  _feat(menu): the open page's menu item has a box without hovering_

* Feat(menu): the open page's menu item has a box without hovering. 
  _The sidebar showed the current page only as bold coloured text; the box
appeared only on hover. The active item now has a soft box in the panel
colour (tint and a 1px ring), a little stronger on hover. Parents of the
open page (e.g. Tools) stay plain._

* Merge pull request #183 from Hiddify-Official/fix/admin-number-stepper. 
  _fix(admins): − / + and typing in limit fields work on phones_

* Fix(admins): limit fields' − and + react to every tap on phones, typing works. 
  _The admin form's limit fields used PrimeVue's InputNumber. Its buttons step on
mousedown and focus the input first, so on a phone the keyboard opens, the
dialog resizes and the tap misses: the buttons needed several taps. It types
through keypress, which Android keyboards don't send, so typed digits mixed
with its formatting and only counted on blur.

NumberStepper (shared): the buttons step on click without taking the focus,
the field is a plain text input with a numeric keyboard that reads what was
typed on every change (Persian and Arabic digits too, decimals up to the
field's precision) and clamps to the allowed range on blur._

* Merge pull request #184 from Hiddify-Official/fix/pwa-dialog-small-screens. 
  _fix(pwa): install guide keeps "Got it" in view on small screens_

* Fix(pwa): install guide keeps "Got it" in view on small screens. 
  _The dialog's content had overflow hidden and no height of its own: on a short
window the bottom (Got it) or, once the button took the focus, the top was cut
off with no way to scroll to it. On phones the sheet was 92vh, which includes
the part under the browser's bars.

Only the guide scrolls now; the buttons stay at the bottom, with a line over
them while there is more above. The dialog is sized to the visible screen
(dvh). Phones and short screens drop the line under the title, and below
640px of height the app icon and the animated scene are smaller._

* Merge pull request #185 from Hiddify-Official/fix/settings-nav-active. 
  _fix(settings): the category picked in the menu stays highlighted_

* Fix(settings): the category picked in the menu stays highlighted. 
  _Clicking a category (e.g. TUIC) often highlighted another one (Advanced
Settings). The IntersectionObserver callback only gets the cards whose
visibility just changed, and the smooth scroll to the clicked card passes
others, so the last card to cross the band won; a card near the end of the
page can't reach the band at all.

The spy now reads the scroll position: the highlighted category is the last
card whose top passed the line under the top bar (or the last card at the
bottom of the page). A category picked in the menu or by a deep link stays
highlighted until the admin scrolls, clicks in the page or uses the keys._

* Merge pull request #186 from Hiddify-Official/feat/users-page-scrubber. 
  _feat(users): drag through the pages of the users list_

* Feat(users): drag through the pages of the users list. 
  _The users list's paginator (a row of PrimeVue links on desktop, only ‹ x–y ›
on phones) becomes PageScrubber, a shared component:
- a bar to drag through the pages: far left the first page, far right the
  last, in every language; a bubble shows the page while dragging; « and »
  at its ends; arrow, Home and End keys work on it. On a wide list it is a
  quarter of the window, between the report and Previous / Next.
- the page numbers around the current one (1 2 3 … 24)
- Previous / Next and a "page [n] of N" field to jump to (Persian digits too)
- "Showing x–y of N"
On a narrow list the parts stack (bar, numbers, then Previous · page · Next).

Dragging the bar keeps the pager where it is on screen: the phone list
measures its cards while they are swapped, which made the browser drop the
scroll to the top on every page change. On phones, Previous / Next, a page
number or a typed page scroll to the top of the page.

The table no longer paginates itself: it gets the current page's rows, as
the phone cards already did, so both use the same pager._

* Feat(warp): WARP routes only after an admin accepts Cloudflare's terms. 
  _- warp_tos_accepted (hidden), off; _v200 keeps it off on upgrades. Traffic goes through WARP only when WARP is on and
  the terms are accepted; turning WARP on in the settings is refused until then.
- admin_v2: a terms dialog in Outbounds and Settings (POST outbounds/warp-terms/), and a banner while WARP is on but
  the terms are not accepted. GET settings/ returns warp_tos_accepted with the categories.
- a parent hands its acceptance to its nodes on the WARP outbound row; an older parent leaves the node alone.
- empty translation entries for openvpn_certificate and openvpn_private_key._

* Feat(admin): add a QR code tool. 
  _Tools > QR code: scan a code from the camera or an image (zxing-wasm) and make one from a link, in the plain or the
Hiddify style. Scanned subscription links open in Text decoders through the navigation state, not the address._

* Ci: remove the Ninja i18n workflow. 
  _Its trigger was commented out, so it never ran._

* Fix(config-health): make the automatic checks opt-in and lighter. 
  _Each check started a core for every config of the subscription and connected through it to the server, after every
start and every 6 hours: hundreds of connections in a few minutes, which hosting providers took for a flood and
suspended servers for (hiddify/Hiddify-Manager#5672).

- new setting config_health_enable (Settings > General), off; _v199 sets it off on existing panels. The scheduled,
  start-up and follow-up checks run only when it is on; "Check now" always works, and the dashboard card says the
  automatic checks are off.
- Xray's "Auto" balancer is not started (its observatory probed every config at once and its result was not used).
- the retry runs only the configs that failed, not the whole subscription (config_tester.run takes a `select` filter).
- one request per config and 4 configs at a time (were 2 and 8)._


## v14.2.0 (2026-11-06)

#### New

* Add shadowtls similar to all sni proxies. 

* Add advanced ip/sni scanner. 

#### Other

* Feat(openvpn): add OpenVPN UDP and TCP, served by hiddify-core. 
  _Two proxies, "OpenVPN UDP" and "OpenVPN TCP": hiddify-core openvpn-server
endpoints on their own ports (one network per endpoint, separate subnets
10.93.0.0/16 and 10.94.0.0/16), listening on all addresses. Users log in
with their uuid; with no user the endpoint is not served. A self-signed
server certificate (migration _v198) is pinned in the client configs.

Clients: an openvpn-client endpoint for the Hiddify app 5+ / sing-box
1.14+, and a .ovpn for the OpenVPN apps from /openvpn (new client core
"openvpn", listed on the user page). No share link.

One switch, openvpn_enable (off by default). The WireGuard endpoint
builder and the .conf download are shared with OpenVPN.

Not counted per user yet: hiddify-core does not tag the connections of
an OpenVPN user, so usage stats and limits do not see them._

* Feat(translations): update template translations and add new branding text fields. 

* Feat(store): implement folder locking for certificate operations and add unused certificate removal functionality. 
  _- Introduced a context manager for exclusive folder locking during certificate writes and removals to prevent conflicts.
- Updated `write_files` and `remove_files` functions to utilize the new locking mechanism.
- Added `names_in_use` and `remove_unused` functions to manage and clean up unused certificates based on domain usage.
- Enhanced `export_all` to call `remove_unused` for better certificate management._

* Feat(admins): filter the admins page by any permission. 
  _The permission filter lists every permission of the edit dialog (with the
same icons) and "No special permissions", instead of only can / can't add
sub-admins._

* Merge. 

* Merge pull request #181 from Hiddify-Official/feat/support-full-text. 
  _feat(branding): support box Lite and Full texts, templates with both_

* Feat(branding): support box Lite and Full texts, templates with both. 
  _The support box gets a Full text (branding_freetext_full, _v197), shown by
"Read More" on the user page; branding_freetext is the Lite text shown in the
box. Empty Full: Read More shows the Lite text when it does not fit, as before.

Admin: the HTML editor edits both (Lite / Full tabs; the toolset switch is now
Basic tools / All tools), View previews both, and every template has a short
Lite version and a Full one; Insert / Replace fills both texts. The user API
sends admin_message_full_html (not the panel's when an admin overrides only
the Lite text)._

* Feat(admins): each admin counts its users' traffic with a reset period like users. 
  _The usage update groups the users' traffic by admin, walks up the admin tree
once per admin and adds it to the admins and all their parents in a single
UPDATE. Admins get a reset period (daily/weekly/monthly/never) and a reset
button in admin_v2; the traffic limit uses this counter. Migration _v196
starts each counter from its users' current usage._

* Fix(mieru): give Hiddify <= 5.5.5 the server IP, it fails when it cannot resolve the name. 

* Merge branch 'dev' of github.com:hiddify/hiddifypanel into dev. 

* Merge pull request #180 from Hiddify-Official/feat/html-editor-templates. 
  _feat(admin_v2): templates button in HTML editor top bar, 14 more designs_

* Feat(admin_v2): templates button in the HTML editor's top bar, 14 more designs. 
  _The template gallery opens from a button next to Preview / Source, in Lite and
Full and in Source mode too (Insert appends to the code there), instead of a
Full-only toolbar icon. The gallery is grouped (contact, news, sales, guides)
and has 14 new support box designs, all within the setting's length limit and
kept unchanged by the panel's HTML sanitizer._

* Merge pull request #179 from Hiddify-Official/fix/meter-ltr. 
  _fix(admin_v2): fill usage bars left to right in RTL languages_

* Fix(admin_v2): fill usage bars left to right in RTL languages. 

* Merge pull request #178 from Dv2Corn/fix/telegram-renew-active-limit. 
  _fix(telegram): Renew no longer turns a user on past max active users_

* Fix(telegram): Renew no longer turns a user on past max active users. 
  _The bot user card checks max_active_users on "Turn on", but "Renew" sets enable as well and skipped
the check, so an admin at the limit could turn disabled users on again by renewing them. Renew now
asks can_activate_more_users() when the user is disabled; renewing a user that is already on is not
one more active user and stays allowed._

* Merge pull request #176 from Dv2Corn/fix/http-switch-non-http-protos. 
  _fix(proxies): turning off HTTP connections no longer drops Shadowsocks 2022 and Mieru_

* Fix(proxies): turning off HTTP connections no longer drops Shadowsocks 2022 and Mieru. 
  _Shadowsocks 2022, Mieru and the DNS tunnels are stored with tls_layer
"http", which for them only means "no TLS layer". parent_enable_keys()
mapped every tls_layer "http" to http_proxy_enable, so turning off
"Allow HTTP Connection" also turned these proxies off. The switch now
applies to them only through their own protocol switches; plain HTTP
proxies (VLESS/VMess/Trojan over WS, HTTPUpgrade, raw HTTP, gRPC,
xHTTP, raw TCP without TLS) still follow it.

Fixes hiddify/Hiddify-Manager#5666_

* Merge pull request #175 from ShawnJim/fix/foxray-subscription-privacy. 
  _fix(user): avoid external HTTPS helpers for Foxray subscriptions_

* Fix(user): avoid external HTTPS helpers for Foxray subscriptions. 

* Merge pull request #174 from miladosos/fix/validate-non-json-server-templates. 
  _fix(templates): overrides of text server templates can be saved_

* Fix(templates): overrides of text server templates can be saved. 
  _The template editor validates a base config before saving it, and the
validator parsed the rendered output of every server base config except
wireguard as JSON5. Seven server templates are plain text: haproxy (HAProxy
config), rust-rpxy-l4 and telemt (TOML), wireguard (.conf), firewall (bash)
and ip_scanner / sni_scanner (Python). Their overrides could not be saved,
even unchanged: validation failed with json5_parse.

- TEXT_SERVER_BASE_CORES (next to BASE_CONFIG_MATRIX) lists them. Validation
  renders them (Jinja errors are still reported) without parsing JSON, and the
  two previews render them as text, as TextServerDriver does when it writes
  the config.
- Validation and preview give these templates the variables they get outside
  the editor: the text driver's extra_jinja (the firewall's public_ports, the
  HAProxy cert dir, the WireGuard NICs) and sample values for the scanner
  scripts. Without them the built-in firewall and ip_scanner templates failed
  with "'public_ports' is undefined" / "'size' is undefined".

Tests render every built-in text server template through the validator and
check that the list stays in sync with the TextServerDriver cores._

* Merge pull request #173 from Hiddify-Official/fix/dashboard-network-rate. 
  _fix(dashboard): network chart shows the server's real upload/download_

* Fix(dashboard): network chart shows the server's real upload/download. 
  _The chart summed every interface. HAProxy, Xray and Hiddify Core pass
each connection to each other over loopback, so the same bytes counted
in both directions (and WARP/WireGuard tunnels counted traffic a second
time): a 40 Mb/s proxied download showed about 40 Mb/s of upload and
85 Mb/s of download, a symmetric chart.

- network_metrics() (and the legacy system_stats()) count only the
  server's physical interfaces (those with a device), or every
  interface but loopback and tunnels when there is none.
- Node health keeps upload in the top half and download in the bottom
  half, with the same range on both sides (the peak rounded to
  1/2/5 x 10^n bits/s, so zero is in the middle and ticks are round).
- Every node in its own colour (upload solid, download dashed; several
  nodes stack per side), labels on the two halves, and a legend with
  each node's current rates (a dash for a node the panel cannot reach).
- The nodes page's live chart uses the node's colour._

* Feat(users): implement functionality to place newly created users at the top or end of the list, enhancing user management experience. 

* Refactor(decoy_upstream): update server configuration for improved SSL handling and backup server setup. 

* Refactor(config_health): enhance config failure notification logic and add retry mechanism. 

* Fix(domain): do not resolve ip if domain is entered in forced cdn ip. 

* Fix(sublink): send fragment= again for apps that do not read FinalMask. 
  _Karing, older v2rayNG and Hiddify <= 5.0.0 only read the share-link
fragment=<length>,<delay>,<packets>; since FinalMask they got only fm= and
imported no fragment. Build it from the domain's finalmask (first length and
delay); Hiddify > 5.0.0 reads fm and does not get it._

* Refactor(configs_api): update Full Xray subscription URL to include ASN parameter and simplify logic. 

* Refactor(apply_users): move quick_apply_users to hutils and update references. 

* Fix(user_driver): handle connection errors gracefully when checking enabled users. 

* Fix(translations): restore "define_mode" key in multiple language files. 

* Fix(telemt): IPv6 public_addr in brackets. 
  _A domain on an IPv6 address gave public_addr = "2001:db8::1:443", which telemt cannot split into
address and port, and the Telegram proxy service failed. Now "[2001:db8::1]:443"._

* Fix(settings): support box title and button text are not ports. 
  _"port" in the key matched "support": branding_support_title and branding_support_more got the
port-number pattern, so typing any text in the HTML editor failed with only "fix the marked fields".
Only keys ending in _port/_ports are ports now; errors of a field edited in another field's editor
show on that owner's row._

* Feat(panel): RAM notice for the proxy cores' users, more panel workers on a big parent panel. 
  _xray and hiddify-core keep every user in every inbound (40 000 users x 106 inbounds = 4 million entries,
~200 MB configs), and a server with too little RAM gets them killed by the OOM killer again and again.

- The server config dump counts the user entries of xray / hiddify-core (generated/core-load.json; the user
  list is dumped again on every change). The admin notices estimate the RAM: 3 KB per entry, 50 MB per core,
  and the panel at 200 MB + 2 MB per user (up to 1 GB). A warning from 50% of the RAM, an error (also as a
  toast) from 80%: reduce the active protocols, disable users or add RAM.
- `panel-workers` CLI: granian workers for hiddify-panel.service, one per 10 000 users on a parent panel
  (at most the CPUs, 2 GB of RAM each, and 4); 1 everywhere else.
- With several workers each one has the scheduler: the backup and the Telegram expiry notices run in one
  of them (run_once: a redis lock kept for an hour).
- The admin notices count the users instead of loading them all._

* Perf(users): users page and bulk actions stay fast with thousands of users. 
  _Users page (admin_v2):
- "All" mounts only the rows / cards on screen (windowed list on phones, PrimeVue virtual scroller on the table);
  selection is a Set lookup instead of a scan per row.
- Bulk actions show what is running: the clicked button spins, the others wait, the bar says "Working on N users…".

Bulk create, up to 10 000 users:
- Limits checked once for the batch, against the chosen owner and the admins above it; owner resolved once.
- WireGuard keys made in-process (three `wg` processes per user before); tags saved with the users.
- New users go to the cores in one batch per driver: xray calls pipelined, the generated config read once,
  one Redis save for SSH. Batches over 100 run after the response; the dialog says links work in a minute or two.

Bulk enable / disable / resets / add days / add limits / delete / tag:
- One UPDATE per chunk in SQL and the users read back in a few queries (one query per user before).
- Active ceiling checked once; cores updated in one pipelined batch, in the background for big ones. A user
  changed again while a batch runs gets that last change once it ends.
- Bulk tag is set-wise (visibility, validation, delete, insert once).
- Telegram message to a big selection sends the ids in the body (broadcast/selection/), not the URL.

User forms:
- Add many users uses the same cards, reset period picker, quick picks, time line and collapsible Advanced
  as the single-user form (shared components in users/components/package/).
- A wrong field or a server error scrolls into view and takes the focus; missing common.done translation added._

* Feat(settings): fix port conflict detection for configuration settings. 

* Fix(haproxy): no https redirect loop behind a CDN that ends TLS and comes in on :80. 
  _Cloudflare Flexible SSL sends the request to :80 with X-Forwarded-Proto: https / cf-visitor; the 301 to https came
back on :80 again (ERR_TOO_MANY_REDIRECTS on the panel and the subscription links)._

* Fix(sublink): configs that failed on xray 26.10 / hiddify-core 5.3 / mihomo 1.19.32; config tester uses the installed cores' versions. 
  _- hiddify-core: VMess cipher named (aes-128-gcm); its "auto" is a cipher id xray 26.10 rejects
- Mihomo: REALITY with X25519MLKEM768 (xray 26.10 refuses the X25519-only hello)
- Mihomo: xhttp download-settings say tls:false and their ALPN instead of taking the upload's
- Mihomo: no trojan over http/h2 (unsupported) and no H1 upload with the download on another server
- config tester and health check: user agents from the installed xray, hiddify-core and mihomo (GET config-tester/apps/)_

* Feat(haproxy): decoy requests go to https first; a Host other than the TLS SNI gets 421. 
  _Only requests no proxy map took (default_decoy): cleartext is redirected to https (301); over TLS, a Host that differs
from the SNI (domain fronting) gets the plain "421 Misdirected Request" other servers answer, instead of the decoy.
The SNI of TLS ended on an earlier hop (:901) comes along as the PROXY v2 authority._

* Feat(telegram): serve the Telegram web proxy domains with telemt's wildcard hosts. 
  _telemt 3.5.16 (allow_wildcard_hosts): the domains on the main public IP share one "*" vhost group, so every user's profile is kept once instead of once per domain (6 domains x 137 users: 1 group instead of 6). A domain on another public IP keeps an exact group (public_addr is fixed per group). Unknown hosts get the decoy in the outer layer, before telemt._

* Feat(branding): support box title/button settings and private config names for domains without an alias. 
  _Support box (user page): its title and View More button can be renamed or hidden, edited in the support text's HTML
editor (branding_support_title/_more and their _show switches, _v194). user_front follows them.

Config names: a domain without an alias is no longer named by its domain in config names, profile titles and
subscription names (domain_label_mode, Settings > General, _v195):
- private (default): its kind and a keyed-hash code, e.g. '☁️ CDN K7Q', which does not reveal the name
- masked: e.g. '⚡ h*y.com', '⚡ 94.*.*.*'
- full: the domain name, as before_

* Refactor(admin): remove the deprecated Flask-Admin pages; admin is admin_v2 only. 
  _admin_v2 (Vue) and its API replaced every legacy page, which were only reachable in
debug mode. Removed:
- panel/admin: the Flask-Admin model views (users, domains, admins, nodes), the old
  Dashboard, Settings, Proxies, Quick setup, Backup, Actions, Terminal and AdminLTE glue,
  and their templates; templates/ admin layouts and hiddify-flask-admin.
- panel/commercial: ProxyDetailsAdmin, ParentDomainAdmin and their templates; the
  admin_prehook event; panel/admin_2.py.
- hiddify.reinstall_action / check_need_reset and hutils.flask.flash_config_success
  (only the old pages used them); the legacy endpoint map in hurl_for.
- flask-admin and flask-adminlte3 dependencies.

Kept and moved: the settings form the admin API builds on, from
panel/admin/SettingAdmin.py to panel/settings_form.py. /admin/ redirects to admin_v2;
a node without a base URL links to admin_v2's Nodes page._

* Refactor(i18n): read Flask translations from translations.i18n JSON, drop .po/.mo. 
  _The .po files were generated from translations.i18n/<lang>.json (flattened keys as
msgids) and compiled to .mo, so they were a stale copy of the JSON (en and my
already differed). Flask-Babel now reads the JSON directly through a JsonDomain:
every _() / gettext / lazy_gettext call in Python and Jinja works as before, with
English as the fallback for keys a language lacks.

- hiddifypanel/json_translations.py: JSON catalogs, loaded once per process.
- remove hiddifypanel/translations (*.po, *.mo) and scripts/auto_translate.py.
- update_translations.sh: only adds new msgids to the JSON files.

scripts/translate_utils.py keeps only update-json (new msgids from pybabel extract into the JSON files); its .po conversion commands are gone._

* Merge pull request #167 from Hiddify-Official/fix/vless-encryption-guard. 
  _# Conflicts:
#	hiddifypanel/translations/en/LC_MESSAGES/messages.mo
#	hiddifypanel/translations/fa/LC_MESSAGES/messages.mo
#	hiddifypanel/translations/my/LC_MESSAGES/messages.mo
#	hiddifypanel/translations/pt/LC_MESSAGES/messages.mo
#	hiddifypanel/translations/ru/LC_MESSAGES/messages.mo
#	hiddifypanel/translations/zh/LC_MESSAGES/messages.mo_

* Fix(proxies): a wrong VLESS encryption key no longer stops Xray. 
  _Xray refuses to start on a VLESS "decryption" it can't parse, and stays
"activating" until the setting is cleared. The panel saved both
settings as free text and put the decryption into every VLESS inbound.

- Settings: VLESS encryption/decryption are checked as Xray parses them
  (method, mode, ticket time or 0rtt/1rtt, padding, key sizes) and must
  come from the same `xray vlessenc` output (the client key is derived
  from the server key), or both be empty. Pasted spaces are trimmed.
  The error says what to paste; the descriptions explain both fields.
- Configs: a stored value that fails those checks (older panel, backup,
  node sync) turns VLESS encryption off for the server and the clients,
  with a warning in the log, instead of breaking Xray._

* Merge pull request #169 from Hiddify-Official/feat/html-editor. 
  _# Conflicts:
#	hiddifypanel/admin_v2/src/features/settings/components/SettingFieldRow.vue
#	hiddifypanel/translations/en/LC_MESSAGES/messages.mo
#	hiddifypanel/translations/fa/LC_MESSAGES/messages.mo
#	hiddifypanel/translations/my/LC_MESSAGES/messages.mo
#	hiddifypanel/translations/ru/LC_MESSAGES/messages.mo_

* Feat(admin): advanced tools in the HTML editor's Full mode. 
  _So nothing needs an outside site, Full mode adds:

- Template gallery: ten ready-made support box designs (banner,
  contacts, announcement, status messages, FAQ, two columns, plan
  card, support hours, social buttons, getting started) with a live
  preview, inserted at the caret or replacing the text.
- Block style: background (colour, or a gradient with its angle), text
  colour, padding, space below, corners, border, shadow, full width
  and line height of the block at the caret, or of its parent.
- Element path under the text (body > div > ul > li): picking an
  element selects it for the block style.
- Table tools while the caret is in a table: rows above/below, columns
  before/after, delete row, column or table.
- Find & replace with a match count (Source: the code editor's own).
- Clean up code: empty and attribute-less spans, empty styles, class
  and data attributes, trailing empty lines.
- Copy the HTML, download it as a file, open an HTML file.
- FAQ item (details/summary).

Escape no longer closes the editor (it closed it from a tool's popup,
losing what was not applied); the window closes with Cancel or ×._

* Feat(admin): built-in HTML editor for the users' support box. 
  _Settings > Customizing User Page > Support Section Text linked to an
outside site to write HTML. The row now has two buttons:

- View: the box as users see it (their page's look, read only).
- HTML Editor: a window with the panel's own editor.
  - Preview / Source: edit the text in place as it looks on the user
    page, or its HTML in the code editor (highlighting, tag
    completion, Format code, line wrap).
  - Lite / Full (remembered): everyday tools, or all of them:
    paragraph and heading formats, font and size, bold to
    superscript, text colour and highlight, alignment, lists, indent,
    quote, link, image, table, divider, box, button, emoji, special
    characters, text direction.
  - OK / Apply / Cancel, a length counter against the setting's limit.

The text is edited in a sandboxed iframe (nothing in it runs). The
user page resets headings, lists and links to plain text, so the frame
does too and the tools write inline styles for them: what looks right
in the editor looks the same on the user page. Enter after a styled
block starts a plain line instead of repeating the block._

* Fix(admin): Monaco language workers load; ship the HTML service. 
  _Monaco's workers got "<ui>/monaco/<hash>/vs/" as their base URL, but
their modules are named "vs/…", so a language worker was looked up
under vs/vs/ and failed (an [object Event] page error). The base is now
the directory above vs/.

The HTML language service (480 KB, loaded only when an HTML editor
opens) is copied with the rest of the prebuilt Monaco, for formatting
and tag completion in the support box's HTML editor. JSON, CSS and
TypeScript services stay out._

* Merge pull request #170 from Hiddify-Official/feat/torrent-block-toggle. 
  _# Conflicts:
#	hiddifypanel/panel/init_db.py
#	hiddifypanel/translations/en/LC_MESSAGES/messages.mo
#	hiddifypanel/translations/fa/LC_MESSAGES/messages.mo
#	hiddifypanel/translations/my/LC_MESSAGES/messages.mo
#	hiddifypanel/translations/pt/LC_MESSAGES/messages.mo
#	hiddifypanel/translations/ru/LC_MESSAGES/messages.mo
#	hiddifypanel/translations/zh/LC_MESSAGES/messages.mo_

* Feat(settings): Block BitTorrent switch that works on every core. 
  _Settings > General had a torrent_block setting that did nothing: its
row was never created (so the switch was not shown), Xray always
blocked BitTorrent and Hiddify Core never did.

- _v192 creates the setting, on by default (as Xray behaved).
- Xray: the bittorrent -> blackhole rule only when it is on.
- Hiddify Core: after the sniff action, BitTorrent is rejected when it
  is on (sing-box recognizes the handshake on any port).
- The switch is an advanced General setting (not essential), with a
  label and description saying what it does, in all languages._

* Merge pull request #172 from Hiddify-Official/feat/config-tester-disable-down. 
  _# Conflicts:
#	hiddifypanel/admin_v2/src/features/config-tester/views/ConfigTesterView.vue
#	hiddifypanel/panel/init_db.py_

* Feat(config-tester): turn off the panel's down configs, restore them later. 
  _After a test, a new card shows this panel's own configs (custom
proxies) the test reached. A tested config belongs to the proxy whose
name its name starts with (the longest one; client/tag.j2 names
configs after their proxy, then the domain…).

- Down (every tested link of the proxy failed) are picked to be turned
  off; partly down ones (some domains still work) stay on unless the
  admin picks them; working ones are listed on request.
- "Turn off" asks first, turns the picked proxies off and shows the
  Apply notice.
- What the tester turned off is kept (config_tester_disabled, a hidden
  config: [[proxy id, time], ...]) and shown at the top of the page
  with "Restore all", which turns them back on only when the admin
  asks. One that cannot be on now (its protocol is off in Settings)
  stays in the list.
- API: GET/POST config-tester/proxies/, POST .../disable/,
  POST .../restore/ (super admins).
- _v193 adds the config key (the str_config key enum only grows when a
  migration runs)._

* Merge pull request #143 from Hiddify-Official/fix/warp-title-plus. 
  _# Conflicts:
#	hiddifypanel/translations/en/LC_MESSAGES/messages.mo
#	hiddifypanel/translations/my/LC_MESSAGES/messages.mo
#	hiddifypanel/translations/pt/LC_MESSAGES/messages.mo
#	hiddifypanel/translations/ru/LC_MESSAGES/messages.mo
#	hiddifypanel/translations/zh/LC_MESSAGES/messages.mo_

* Fix(admin): the WARP settings section is called "WARP", without "➕" 
  _The section's title (config.warp.label) read "WARP➕" in the Settings list
and on its card. The Persian title was already "WARP". The JSON sources
and the server's .po/.mo catalogs get the same text; the catalogs were
recompiled with pybabel (only that entry and the header change)._

* Merge pull request #142 from Hiddify-Official/feat/icon-hover-motion. 
  _# Conflicts:
#	hiddifypanel/admin_v2/src/assets/sakai/layout/layout.scss_

* Feat(admin): the side menu and Settings icons come alive on hover. 
  _The icons only wobbled a little on hover. Now the icon stays as it is and
only its glyph moves, each in its own way: the house hops, the users nod,
the plane flies off and comes back, the gear turns, the heart beats, the
lock shakes, the cloud drifts, ... (_icon-motion.scss, one map of icon ->
keyframes for both places). The motion repeats with a short rest while the
mouse stays on the item; the icon clips the glyph, so a glyph that leaves
comes back in cleanly. Nothing moves on touch or with reduced motion._

* Merge pull request #139 from Hiddify-Official/feat/dashboard-node-flags. 
  _# Conflicts:
#	hiddifypanel/admin_v2/src/features/dashboard/components/NodeHealthCard.vue
#	hiddifypanel/admin_v2/src/features/nodes/views/NodesView.vue_

* Feat(admin): country flags beside the nodes in the dashboard's Node health. 
  _Each node's country comes from its address, by the same cached MaxMind
lookup as the Nodes page; This server's from its own public IP. The flag
shows before the name in the legend, the table and the phone cards; the
flag helpers move to shared/utils/country.ts for both pages._

* Merge branch 'dev' of github.com:hiddify/hiddifypanel into dev. 

* Merge pull request #164 from Hiddify-Official/fix/api-docs-mobile. 
  _fix(api-docs): readable API page on phones_

* Fix(api-docs): readable API page on phones. 
  _The API page (Stoplight Elements, APIFlask's docs) always used its
"sidebar" layout: on a phone the sidebar took the screen and squeezed the
content into a narrow column. Elements' "responsive" layout keeps the
sidebar on wide screens and turns it into a menu (☰) on narrow ones._

* Merge pull request #146 from Hiddify-Official/fix/node-health-rows. 
  _fix(dashboard): Node health rows the same height, names centred_

* Fix(dashboard): Node health rows the same height, each name in the middle. 
  _A node without a known host name (an offline one) had no second line under
its name, so its row was shorter, and in the others the two lines put the
name above the middle. The host name now follows the name on the same line,
small and grey, so every row is one line with the name centred; the Offline
tag is no taller than a line of text._

* Merge pull request #145 from Hiddify-Official/fix/domain-cert-errors. 
  _fix(domains): no "none" domains; certificate errors in plain words_

* Feat(domains): a failed certificate opens with "Show more" 
  _The certificate error took a block under the row, so a row with an error
was twice as tall as the others. The badge line now says why in a few words
("Not a real domain name") with a "Show more" button; the full story
(plain-words lead, numbered steps, Try again, the CA's message under
Technical details) unfolds under the row in a card of its own, and "Show
less" closes it. Closed, the row keeps the height of the others (#152)._

* Fix(domains): no "none" domains when the IPv4 is not found; plain-words certificate errors. 
  _The first setup named the server's default domains after
str(get_ip_str(4)): on a server whose public IPv4 was not found (an
IPv6-only server) that made "none" and "none.sslip.io", which never get a
certificate, so the Domains page showed "Certificate failed" on them for
good.

- _default_domains(): the IPv4 and <IPv4>.sslip.io, else <IPv6>.sslip.io,
  else none at all.
- _v191 removes "none" and "none.sslip.io"; only when they are the
  server's only domains do its default names take their place first.
- Domains page: a failed certificate says why in plain words (not a real
  domain name, the domain does not point here, port 80 closed, CAA record,
  the CA did not answer, other) with numbered steps; the CA's message is
  under Technical details._

* Merge pull request #140 from Hiddify-Official/fix/note-peek-flash. 
  _fix(users): note sheet no longer flashes at the page's top left_

* Fix(users): the note sheet no longer jumps to the page's top left. 
  _Moving the mouse over the sheet's border or arrow left the inner box that
listened for it, so the sheet started closing. Coming back reopened it
anchored to that inner box, which is removed once the sheet closes, so it
showed at the page's top left corner for a moment and closed.

The sheet now always opens under the note's words, and the whole popover
(border and arrow included) counts as being on the sheet._

* Merge branch 'dev' of github.com:hiddify/hiddifypanel into dev. 

* Merge pull request #171 from DrvpnTM/fix/infer-proto-missing. 
  _fix(custom-proxy): restore infer_proto_from_categories_

* Fix(custom-proxy): restore infer_proto_from_categories. 
  _The helper was removed in acb69a0d but is still called when a proxy is
saved without a protocol, so saving a new proxy failed with NameError._

* Merge pull request #168 from Hiddify-Official/feat/support-box-html5. 
  _feat(admin): HTML5 and inline styles in the users' support box_

* Fix(admin): keep logical CSS properties in the support box. 
  _margin/padding/border-inline-start and the like (what right-to-left
pages use) and the list-style shorthand were dropped on save._

* Feat(admin): HTML5 and inline styles in the users' support box. 
  _The support box text (branding_freetext) was cleaned with bleach's
defaults: div, section, table and the like were escaped and shown as
code on the user page, and style/align and other attributes were
dropped. The per-admin user page setting was not cleaned at all.

Both now go through hutils/user_html.clean_user_html:
- HTML5 text, block, list, table and media tags with their usual
  attributes (style, align, dir, class, colspan, width…);
- inline CSS limited to text, colour, box, flex and grid properties,
  with no positioning and no url(), so the box can't cover the page or
  load anything;
- no scripts, handlers, frames, forms or <style> (removed with their
  content); links and media only over http(s), mailto, tel and tg.

bleach's CSS sanitizer needs tinycss2: bleach[css]._

* Merge pull request #166 from Hiddify-Official/fix/responsive-audit. 
  _fix(admin): responsive and glass-theme layout fixes across the panel_

* Fix(admin): only the logo in the top bar when the name does not fit. 
  _On a narrow phone the panel's name ended in "…" (HiddifyM…). It is now
shown only when it fits whole: the top bar measures it on every resize
(and language change) and hides the name and version otherwise, so only
the logo stays. The link keeps the name as its aria-label._

* Fix(admin): glass theme bars cover what scrolls beneath them. 
  _Sticky and fixed bars took the thin card glass (52-58 % opaque, most
with no blur), so the page passing under them showed through their
buttons: the Settings save bar, the Send message bar, the user dialog's
actions, the SSH commands panel, and on phones the settings categories
and Quick setup's buttons. One mixin (caddy-bar: the strong glass with
a blur, like the top bar) is used by all of them; the default theme and
the glass cards are unchanged._

* Fix(admin): top bar actions stay on screen on small phones. 
  _At 320 px the top bar (2rem padding, menu button, logo, four 2.5rem
actions 1rem apart) was wider than the screen: the last actions were cut
off on every page. On phones the logo now gives way (its title ends in
"…"), and up to 420 px the padding and the gaps are smaller._

* Fix(admin): switches keep their size next to long labels. 
  _On phones a ToggleSwitch in a flex row with a long label (Send message's
"Add each user's usage and buttons", the domain dialog's Resolve IP and
ECH) was shrunk by flex: the track got narrower than the knob, which
stuck out of it when on. One global rule keeps every switch at its size
(flex-shrink: 0), so no other row can do it again._

* Merge pull request #165 from Hiddify-Official/fix/settings-nav-glass. 
  _fix(admin): readable settings bar on phones in the glass theme_

* Fix(admin): readable settings category bar on phones in the glass theme. 
  _On phones the settings categories stick under the top bar while the page
scrolls beneath them. In the glass theme their background is the thin
card glass with no blur, so the settings' text showed through the chips.
Below 992 px the bar now uses the strong glass with a blur, like the
other bars of the theme; desktop and the default theme are unchanged._

* Merge pull request #162 from Hiddify-Official/feat/settings-option-icons. 
  _feat(admin): coloured icons for settings options_

* Feat(admin): coloured icons for settings options. 
  _Each select option in Settings now has an icon that says what the option
says, on a soft tile of its own colour: Low / Middle / High as one, two
and three level bars, No Wait a bolt, Standard a shield, WARP's Disable /
All / Only Blocked and Local a ban / globe / filter, uTLS the browser or
system, the proxy cores, Release / Beta, and the countries' flags (Russia
included). The WARP mode description uses the same icons as its options.
Options without an entry keep their label as before._

* Merge pull request #161 from Hiddify-Official/feat/no-emoji-all. 
  _feat(admin): icons and SVG flags in place of emoji_

* Merge branch 'dev' into feat/no-emoji-all. 

* Merge pull request #160 from Hiddify-Official/feat/dns-presets. 
  _feat(admin): DNS server picker with presets_

* Feat(admin): DNS server picker with presets, applied to the OS too. 
  _Settings > DNS Server is now a grouped dropdown: normal DNS (Cloudflare,
Google, Quad9, OpenDNS, Control D), ad blocking (AdGuard, Control D,
Comodo) and ad blocking + adult filter (AdGuard Family, Control D), each
with its two addresses, plus "Custom" for up to four IPv4/IPv6 addresses
(checked before saving). The old single "1.1.1.1" value shows as
Cloudflare.

dns_server may now hold several comma-separated IPs: hiddify-core uses
the first one and masterdns all of them before its defaults._

* Merge pull request #159 from Hiddify-Official/feat/ios-rounded-fields. 
  _feat(admin): iOS-style rounded corners on every field and dropdown_

* Feat(admin): iOS-style rounded corners on every form field and dropdown. 
  _Form fields had Aura's 6px corners. The theme preset now gives every form
field one soft radius (12px: text, number, password, search, date, Select,
MultiSelect, AutoComplete, Textarea, input groups, and the chip inputs that
follow --p-inputtext-border-radius), their dropdown panels 14px and the
options in them 8px. Rounded but not a pill; elements that were pills stay
so. Sizes and behaviour are unchanged._

* Merge pull request #158 from Hiddify-Official/fix/caddy-mobile-menu. 
  _fix(admin): the phone menu reads clearly on the light glass themes_

* Fix(admin): the phone menu reads clearly on the light glass themes. 
  _On a light glass (colour) theme the side menu is the light glass of the
cards. On phones it slides in over the page and its dark mask, which showed
through and made the menu grey and murky. Below the desktop layout the
light theme now takes a glass between the light and the dense one (about
70%) with a stronger blur: the page still glows through, the text reads
clearly. The dark theme and desktops are unchanged._

* Merge pull request #157 from Hiddify-Official/feat/mobile-menu-tab. 
  _feat(admin): a tab on the screen's edge opens the menu on phones_

* Feat(admin): a tab on the screen's edge opens and closes the menu on phones. 
  _On phones and tablets the side menu opened only from the top bar's ☰. A
small tab now sits at the middle of the screen's start edge: a tap slides
the menu in (the sidebar's own transition), the tab rides along at its edge
with its arrow turned back, and a second tap slides it out. RTL follows the
start edge; desktops do not show it. Solid on the glass themes._

* Merge pull request #156 from Hiddify-Official/fix/domain-switch-rtl. 
  _fix(domains): the edit dialog's switches stay inside their cards_

* Fix(domains): the edit dialog's switches stay inside their cards. 
  _In the domain dialog's Advanced, the "Resolve IP" and ECH switches sat in a
flex row with their text and shrank when the text was long (Persian, two
cards side by side). PrimeVue slides the handle by the switch's set width,
so a squeezed switch put its handle outside the track and the card. The
switch keeps its width now and the text wraps._

* Feat(admin): Lion and Sun flag for Iran. 
  _Iran's flag in the panel (country setting, the Persian language, nodes
in Iran) is the Lion and Sun flag: the public-domain state flag of
1964–1980 from Wikimedia Commons, cropped to 4:3 around the emblem like
the other flags._

* Feat(admin): icons and SVG flags in place of emoji. 
  _Emoji still reached the admin panel through text from the server (setting
descriptions, option names, labels with a mid-text warning, notices,
template-variable help, generated proxy names, domain aliases) and from
the UI itself (language and node flags, the Telegram demo, the broadcast
preview buttons, the drag-handle glyph in the domains help).

- emoji-icons.ts maps every emoji used in the translations to a PrimeIcon
  of the same meaning (warnings orange, bans red, coloured dots keep
  their colour); IconText renders plain text with them, iconizeHtml does
  the same for sanitized HTML. The strings keep their emoji for the
  legacy pages and the Telegram bot.
- Flags are SVG images from flag-icons (one small file each, never
  inlined), so they look the same on Windows, which has no flag emoji.
- Select options keep an emoji-free text for screen readers and typing;
  toasts and server error messages drop the emoji, since they show their
  own severity icon._

* Feat(admin_v2): grouped, searchable "Show configs of" picker on the Domains page. 
  _- New ShowDomainsPicker: an "All domains" switch, then one section per server
  (this server first, then nodes), each grouped as Fake TLS & Reality, CDN, then
  real certificate; search, quick filters with counts, tick a server or group at
  once; rows show each domain's alias and download domain.
- domains-page API: show_options now include each domain's download domain.
- "Show configs of" is offered on sub-link domains, or on every domain while no
  sub-link domain exists (no longer limited to real-certificate domains)._

* Merge branch 'dev' of github.com:hiddify/hiddifypanel into dev. 

* Merge pull request #155 from Hiddify-Official/fix/show-domains-cdn. 
  _fix(domains): a new domain is offered in "Show configs of" at once_

* Fix(domains): a domain just added is offered in "Show configs of" at once. 
  _The edit dialog's "Show configs of" list came only with the options call,
which takes seconds (it works out the proxies that fit each kind of
domain: about 5 s on the test server) and was asked again after every
change. A domain just added (e.g. a CDN domain with valid TLS) was missing
from the list, or the list was empty, when the dialog was opened before
that answer.

The list is quick to build (10 ms), so it now comes with every domains
list (load, add, edit, delete, reorder) and the dialog uses it; the options
call still sends it for older pages._

* Merge pull request #154 from Hiddify-Official/feat/node-os-logo. 
  _feat(nodes): the node's OS as its card's logo, details on a click_

* Feat(nodes): each node's operating system, as its card's logo and on a tap. 
  _The card's icon was the same server glyph for every node. A node's panel now
reports its operating system in the dashboard's host info (/etc/os-release:
ID, NAME, VERSION_ID, PRETTY_NAME; kernel and architecture), and the new
nodes/<id>/os/ asks a node for it with the parent's key (kept an hour).

The card shows the OS as an app icon in the panel's soft style (Ubuntu,
Debian, CentOS, Rocky, Alma, Fedora, Alpine, Arch, openSUSE, Red Hat, Mint,
Gentoo, FreeBSD; Tux for any other Linux; the old glyph when not known): a
tile tinted with the brand colour, a gloss and a fine border, the logo in
the brand colour (a lighter one in the dark theme for black / navy brands).
With the mouse on it the logo turns and bounces and a band of light sweeps
the tile. A tap opens a small popover with the OS, its version, the kernel
and the architecture. Logos from Simple Icons (CC0)._

* Fix(server_ip): prevent auto-discovered IPs from being registered to the same machine. 
  _Added a check in the bulk_register method to skip registering auto-discovered IPs if they belong to the current machine. This ensures that only unique child IDs are processed, improving data integrity during bulk operations._

* Refactor(domains): simplify domain row structure and improve layout consistency. 
  _Updated the DomainsView component to streamline the rendering of domain rows. Removed the conditional class for chosen proxies and adjusted the layout logic to ensure all proxies and configurations are displayed consistently. This change enhances the visual alignment of domain rows, maintaining uniform height and improving overall readability._

* Merge pull request #152 from Hiddify-Official/fix/domain-row-height. 
  _fix(domains): every domain row the same height_

* Fix(domains): every domain row the same height. 
  _A row without a line of chosen proxies was shorter than one with it (65 vs
87 px), and the fake-TLS front domains were drawn smaller. Every row's head
is now at least as tall as a row with that line, with its lines kept
together in the middle, so nothing moves inside a row; the fronts keep
their quieter look at the same size. Phones are unchanged (the cards were
already the same height there)._

* Merge pull request #151 from Hiddify-Official/feat/domain-badge-cards. 
  _feat(domains): certificate details and TLS modes on hover cards_

* Feat(domains): a certificate's full details and the TLS modes on hover cards. 
  _Hovering a domain's certificate badge showed a few lines of text (a hint,
the issuer, the expiry), and a Reality / Fake badge only "Fake and Reality
TLS domains do not need a certificate of their own".

- The domains API reads the stored certificate (cached per PEM): when it
  was issued, the names it covers, its key and the issuing organisation;
  with the stored fingerprint and auto-renew.
- The certificate badge opens a card in the badge's colour: its state and
  hint, a bar of the life left with the issue and expiry dates (amber under
  three weeks, red under one), then issued by, covers, key, auto-renew,
  fingerprint, and the last error when it failed.
- A TLS mode badge (Reality, Fake, DNS, a built-in server's fake-TLS name)
  opens a card that says what the mode does, that it needs no certificate
  and which name (SNI) it shows. Solid on the glass themes._

* Merge pull request #147 from Hiddify-Official/feat/dashboard-tile-tips. 
  _feat(dashboard): readable hover cards for tiles and charts_

* Fix(dashboard): the usual pointer over the top tiles. 
  _A tile with a hover card set cursor: help, so the pointer turned into a
question mark over the four tiles; it stays the usual pointer now._

* Fix(dashboard): a tile's sparkline tip next to the pointer. 
  _The tip (day and value) is position: fixed, but the tile lifts on hover with
a transform, which makes the tile its containing block: the tip landed as
far below as the tile is from the top of the page, often behind the cards
below. It is rendered in <body> now (Teleport), and under the pointer so
it does not cover the tile's big number._

* Feat(dashboard): the charts' hover card like the tiles'; solid on glass themes. 
  _- Every dashboard chart shows the page-text tooltip (it was the canvas one
  in left-to-right languages) as the tiles' card: the hovered point on top,
  a row per series (its colour, its name, the value in bold at the end),
  totals under a dashed line (_chart-tip.scss).
- A tile's sparkline tip: the day quiet, the value bold in the line's
  colour.
- The colour (glass) themes make the content background see-through, so
  the page's text showed through these cards; they get a solid surface
  there._

* Feat(dashboard): the KPI tiles' hover card, readable. 
  _Hovering a top tile showed its numbers as wrapped "label: value" lines of
white text on the dark tooltip. It is now a light card in the page's
colours: the tile's icon and name, then one row per number with the label
at the start and the value, bold, at the end. The tile's own number comes
first in the tile's colour; dark mode and RTL follow the theme._

* Merge pull request #148 from Hiddify-Official/fix/config-health-labels. 
  _fix(dashboard): card titles and Config Health app names in title case_

* Fix(dashboard): card titles in title case. 
  _The dashboard's cards read Usage Trend, Usage Comparison, Users Trend,
Users Comparison, Config Health and Node Health (the notice that points to
Config Health too). The Config Health card's apps read "Hiddify / Sing-Box"
and "XRay (v2rayN, v2rayNG, Happ, …)"._

* Merge pull request #138 from Hiddify-Official/fix/sidebar-keep-active. 
  _fix(admin): keep the open page's menu entry in view after a reload_

* Fix(admin): keep the open page's menu entry in view after a reload. 
  _A reload started the side menu scrolled to the top, so a page low in it
(Templates, Backup, …) was out of sight. The menu now scrolls its entry to
the middle on load and when the phone's menu opens; after a move from within
a page it only scrolls when the entry is out of view (no jump on a click in
the menu)._

* Merge pull request #137 from Hiddify-Official/fix/base-config-labels. 
  _fix(admin): proper names and colors for cores, sides, template categories_

* Feat(admin): names and colors for template categories. 
  _Server Inbound, Client Outbound and Base Config instead of the raw values,
each with a color of its own: a tag in the Category column, a dot in its
filter, and the name in the editor's select._

* Feat(admin): core colors in the templates' core filter. 
  _Like Base Configs and Proxies: each core's color before its name, sorted by
name._

* Feat(admin): core colors in the core filters. 
  _The Core filter of Base Configs and the Server core filter of Proxies show
each core's color before its name, like the Categories filter; the proxies'
Server core tags get that color too (they were all plain), and the filter
lists sort by name._

* Fix(admin): proper names for base config sides and cores. 
  _Side shows "Server" / "Client" and every core its name (Clash, DNS Proxy,
Firewall, HAProxy, Hiddify Core, IP Scanner, Rust-rpxy-L4, SingBox, SNI
Scanner, SubLink, Telemt, WireGuard, XRay) in the list, its filters (sorted
by name) and the editor, instead of the raw values._

* Merge pull request #135 from Hiddify-Official/feat/proxy-off-dim. 
  _feat(admin): fade switched-off proxies in the proxy list_

* Feat(admin): fade switched-off proxies in the proxy list. 
  _A proxy that is off (or kept off by a parent setting) gets a veil of its
row's colour over its cells, so on and off read at a glance; its switch and
buttons stay clear, and the row comes back on hover._

* Merge pull request #134 from Hiddify-Official/feat/smooth-reorder. 
  _feat(admin): live, smooth drag to reorder domains and users_

* Feat(admin): live, smooth drag to reorder domains and users. 
  _Domains (desktop and phone) and the users table now move like the phone
user cards: the dragged row follows the pointer, the rows it passes slide
aside, and on release it glides into place (Escape puts it back). One
shared composable, useDragSort, replaces the browser's own drag (which only
showed a drop line) and PrimeVue's row reorder; the order is saved as before._

* Merge pull request #133 from Hiddify-Official/feat/mobile-user-reorder. 
  _feat(admin): move users by a drag handle on phones too_

* Feat(admin): move users by a drag handle on phones too. 
  _The users page's cards get the table's drag handle: a finger (or mouse) on
it lifts the card, the cards it passes make room, and the page scrolls near
the screen edges. The drop is saved like a table row reorder (pinned users
stay above the others, a group stays within its admin); muted with a hint
while a sort orders the cards._

* Merge pull request #132 from Hiddify-Official/fix/ping-panel-opaque. 
  _fix(admin): solid ping panel in the colour themes_

* Fix(admin): solid ping panel in the colour themes. 
  _The Smart Caddy themes turn --p-content-background into see-through glass,
so the node card's text showed through the ping panel lying over it._

* Merge pull request #131 from Hiddify-Official/feat/login-animated-bg. 
  _feat(login): flowing colour waves behind the admin sign-in card_

* Feat(login): flowing colour waves behind the admin sign-in card. 
  _A WebGL canvas draws soft, never-repeating colour waves (domain-warped
simplex noise, light and dark palettes) at half resolution, paused while
the tab is hidden and still under reduced motion. The CSS blobs stay as
the fallback when WebGL is missing, and drift faster._

* Merge pull request #129 from DrvpnTM/fix/backup-server-ips. 
  _fix(backup): do not restore the old server's auto-detected IPs_

* Fix(backup): do not restore the old server's auto-detected IPs. 
  _A backup carries the server IPs found on the machine it was made on
(is_auto). Restored on another server they were added to its IP list,
so the new-domain dialog offered the old server's IPs for the DNS
record next to the real ones. Skip this server's auto-detected IPs when
restoring: the server finds its own again; IPs added by hand and other
nodes' IPs are restored as before._

* Merge pull request #126 from Hiddify-Official/feat/sync-log-readable. 
  _feat(nodes): recent syncs in words, with names, secrets hidden_

* Merge branch 'dev' into feat/sync-log-readable. 

* Merge pull request #125 from Hiddify-Official/fix/node-unreachable-error. 
  _fix(nodes): explain unreachable nodes, re-check, notify_

* Feat(nodes): an unreachable node in the notifications; other node errors explained. 
  _The top bar's notifications list each node this panel cannot reach, with the
reason and what to do (nodes/problems/, checked at most every 2 minutes); a
check on the Nodes page updates it at once. "Sync now", the dashboard's disk
details of a node and the Ping window say why in the panel's words too._

* Fix(nodes): Sync details explains why the node could not be asked. 
  _The dialog showed the raw HTTP error with the node's secret path. It now shows
the same explanation card as the Nodes page (what happened, why, what to do,
technical details to copy) with a Check again button._

* Fix(nodes): explain why a node is not reachable and how to fix it, check again. 
  _"Not reachable" and the live charts showed the raw HTTP error, with the node's
secret admin path. The panel now sorts the failure (key refused, timeout,
refused, DNS, TLS, CDN, not the panel, node error, no address) and the Nodes
page explains it in the panel's language: what happened, why, what to do, and
the technical text behind a copy button. A refresh button next to "Not
reachable" checks the node again._

* Merge pull request #124 from Hiddify-Official/feat/icon-hover. 
  _feat(admin): menu and Settings icons come alive on hover_

* Feat(admin): menu and Settings icons come alive on hover. 
  _A soft pop and sway when the mouse is over a side menu item or a Settings
category; only with a mouse, and not when reduced motion is asked for._

* Merge pull request #122 from Hiddify-Official/fix/idle-navigation. 
  _fix(admin): menu clicks do nothing after the panel was updated_

* Fix(admin): a menu click does nothing after the panel was updated. 
  _A tab left open across an update still asks for the old build's page files,
which are gone (404), and the router dropped the error: the click did nothing.
On such an error, load the page it was going to from the server (the new
build); once per address within 10 s, so a really missing file cannot loop._

* Merge pull request #120 from Hiddify-Official/feat/short-names. 
  _feat(admin): shorten long user names, full name on hover_

* Feat(nodes): long names shortened in Sync details' user and admin lists. 
  _The lists behind the Users and Admins tiles in Sync details cut a name after
20 letters (15 on a phone) with "…", the full name on hover, like the Users
page. The cut is in shared/utils/short-name.ts for both._

* Fix(admin): keep a long name inside the link dialog's title. 

* Feat(admin): shorten long user names (20 letters, 15 on phones), full name on hover. 

* Feat(nodes): recent syncs in words, with names, secrets hidden. 
  _Each recent sync in Sync details was a kind, a source tag, a number and
key=value pairs; opened, short ids and the raw JSON. Now it says what
happened ("5 users received from the main panel", "Traffic of 2 users sent
to the main panel") with its direction, and opened it lists the users,
admins, outbounds or domains by name with their state. The JSON stays behind
"Technical data", with secret values (keys, passwords, tokens) hidden._

* Merge branch 'dev' of github.com:hiddify/hiddifypanel into dev. 

* Merge pull request #116 from Hiddify-Official/fix/users-rtl-sort-mask. 
  _fix(users): blank Users page on phones in RTL_

* Fix(users): blank Users page on phones in RTL (sort strip mask on the whole page) 
  _":global([dir='rtl']) .u-sorts" compiles to a bare [dir='rtl'] {} in scoped CSS, so in RTL the
sort strip's fade mask was applied to the page itself; phone browsers then stopped painting the
page part way down. The fade is now a gradient drawn over the strip's end (html[dir='rtl'] for
its direction), with no mask-image._

* Merge pull request #117 from Hiddify-Official/fix/node-register-locale. 
  _fix(nodes): adding a node fails with "outside of request context"_

* Feat(nodes): Add node errors in the panel's language: where, what happened, what to do. 
  _The error box shows which side failed (icon and title), one sentence on what
happened and a "What to do" box, all translated; the registration id and a
"Copy technical details" button stay for support. The node's raw (English)
message is no longer shown, only copied. Texts are split into nodes.errors
(what) and nodes.errorFix (what to do) for every code, in English and Persian._

* Fix(nodes): "Working outside of request context" when adding a node. 
  _The node registers in a background job (no request), and the locale selector
read request.base_url: the first translated text in the job raised, so a
registration that failed for a real reason came back as a bare HTTP 500.
get_locale now falls back to the request's choice or the admin language
outside a request.

The parent shows a 5xx from the node as its own error (node_error: an internal
error on the node, see its log under the registration id) with the node's
message, instead of "the node refused" and the raw JSON body._

* Merge pull request #118 from Hiddify-Official/feat/users-note-filter. 
  _feat(users): "Note" in Filter by tag_

* Feat(users): "Note" in Filter by tag. 
  _Filter by tag gets a "Note" entry after "Pin" (notebook icon, with its count): it lists the
users an admin wrote a note for, alone or together with tags, like "Pin"._

* Merge pull request #119 from Hiddify-Official/feat/note-preview. 
  _feat(users): short note beside the name, a note mark next to Telegram_

* Feat(users): a note's first three words beside the name, a note mark next to Telegram. 
  _The note beside a user's name shows its first three words and "…" when there is more;
hovering, focusing or tapping them opens the whole note on the ruled notebook sheet, kept
open while the pointer is on it. Users with a note also get a notebook mark in the row's
extras, next to Telegram (table and phone cards): only a mark, nothing on hover. The sheet
is its own component (NoteSheet), shared with the Admins page's notebook button._

* Feat(admin): notes on a notebook sheet next to Edit on the Admins page. 
  _A notebook button before Edit, only on admins with a note, opens the note on a small
pale-yellow ruled sheet (NoteButton). The Admins page loses its Note column._

* Fix(render): render the gettext helper without flask-babel. 
  _dump-client-configs and some CLI paths have an app context without flask-babel
registered: the translation helper fell back to the message id and failed on a
missing locale, which broke xray and sublink rendering there._

* Feat(domain): warn when a REALITY domain does not support X25519. 
  _REALITY authenticates through the client's X25519 key share. A site that only
accepts NIST curves (x1.com) answers with a HelloRetryRequest, the server then
relays the real site and every client fails. A REALITY domain is now checked
with a TLS 1.3 ClientHello offering only X25519; saving one that fails shows a
warning, and the domain wizard and picker treat it as not REALITY friendly._

* Fix(client): config fixes found testing every config in hiddify-core and Xray. 
  _- VLESS (hiddify-core / sing-box): Vision flow only on TCP+REALITY, as in the
  sublink and Xray templates; it was set on WS/gRPC/XHTTP too and broke them.
- A subscription has the panel's own proxies only: another child's proxies (its
  node configs too) were rendered on this panel's domains, not served, and came
  out twice ("tag §1").
- VLESS without encryption and Trojan over plain HTTP are never offered.
- gRPC over plain HTTP (h2c) presets start disabled: CDNs do not pass it.
- hiddify-core: raw TCP (VLESS / VMess / Trojan without a transport) and raw
  HTTP over TLS / REALITY ("version": 1 of the http transport, Hiddify 5.1+).
- SS FakeTLS client: no "tls" field (the simple-obfs plugin makes the TLS look).
- Xray: Hysteria 2 and plain Shadowsocks 2022 outbounds; WebSocket "host"
  instead of the deprecated Host header; an HTTP/1.1 xhttp leg uses the
  "android" uTLS hello, since Xray's chrome hello offers h2 whatever "alpn"
  says and a CDN then answered in HTTP/2._

* Fix(server): raw Trojan over REALITY, SS FakeTLS in hiddify-core, rpxy-l4 untyped streams. 
  _- REALITY termination: what is not VLESS goes, per ALPN, to a Trojan inbound of
  its own domain, which serves raw Trojan over REALITY and passes the rest on to
  the gateway as before (Trojan clients offer h2 too, so ALPN alone could not
  tell them apart).
- SS FakeTLS is a hiddify-core inbound with its simple-obfs server (obfs_mode
  tls) instead of the obfs-server service; a stranger is passed to the TLS decoy
  of :443 through the decoy-tls front (no PROXY header needed).
- rpxy-l4 takes a stream for TLS only when every record it read is a handshake
  record, so a simple-obfs ClientHello followed by data in the same read was
  sent to the default route. Its untyped streams now go to HAProxy, which finds
  the SNI proxies again.
- Xray's raw HTTP Trojan inbound takes no PROXY protocol: behind it Xray's first
  read is cut at 256 bytes and the Trojan inbound rejected a short request (400).
- hiddify-core 5.1 (sing-box 1.14+): remote rule-sets get an HTTP client of
  their own, else the core refuses to start._

* Fix(proxy): improve handling of HTTP and HTTPS traffic in HAProxy configurations. 
  _- Updated comments for clarity on HAProxy's handling of cleartext and TLS traffic.
- Adjusted backend routing to ensure proper handling of plain HTTP after TLS termination.
- Enhanced frontend configurations to differentiate between cleartext and post-TLS traffic.
- Ensured that redirects to HTTPS are correctly applied based on client connection type._

* Fix(proxy): keep node-configs when HTTP proxies are off; fix legacy child ping. 

* Fix(proxy): keep User Configs when HTTP proxies are off (#5622) 

* Fix(proxy): omit VLESS Vision flow on non-REALITY links (#5640) 
  _Only emit xtls-rprx-vision for TCP+REALITY (terminator); WS/gRPC/XHTTP
subscription and client configs no longer get a bogus flow._

* Feat(domains): per-domain FinalMask tricks with TLS Fragment + custom JSON. 
  _Move tricks into Advanced, hide panel tls_fragment settings, and emit
FinalMask {tcp:[{type:fragment,...}]} for clients instead of dialerProxy._

* Feat(users): bulk-create users from Add menu and export their links. 
  _Add a split-button action to generate many users with a shared package
and name prefix, then show copy/downloadable subscription links (#4918)._

* Feat(admins): add grantable capabilities  for sub-admins. 
  _Let parents control what agents can do (preferred outbound, sublinks,
domains, outbounds, …) and block granting capabilities they lack (#5645)._

* Feat(security): enhance session security and enforce HTTPS redirects. 

* Merge branch 'dev' of github.com:hiddify/hiddifypanel into dev. 

* Merge pull request #105 from Hiddify-Official/feat/donation-icons. 
  _feat(donation): icons instead of emoji, other help behind Show More_

* Feat(donation): icons instead of emoji, no intro text, other help behind Show More. 
  _The dialog builds its own text from admin_v2 keys instead of the server's
Donation.description HTML: a Payment Methods heading, the wallets, then
"We need also other help" (closed by default) with an icon per item and
the contact address._

* Merge pull request #108 from Hiddify-Official/feat/users-mobile-sort. 
  _feat(users): sort buttons for the phone cards_

* Feat(users): sort the phone cards like the table's columns. 
  _Small buttons next to Select all, one per sortable column (ID, status,
name, usage, expiry, last connection): a tap sorts ascending, the next
descending, the third goes back to the admin's own order._

* Merge pull request #111 from Hiddify-Official/feat/apply-log-telegram. 
  _feat(apply): send a log to my Telegram from the Actions page_

* Feat(apply): send a log to my Telegram from the Actions page. 
  _A Telegram button next to View and Download sends the whole log (as the
download gives it) to the admin's Telegram through the panel's bot. It shows
only when the panel has a bot, and stays disabled until the admin has
connected Telegram (My account)._

* Merge pull request #109 from Hiddify-Official/fix/account-topbar-active. 
  _fix(admin): My Account stays visible in the top bar when open_

* Fix(admin): My Account stays visible in the top bar while its page is open. 
  _The active style used the primary color, which is the default themes' top
bar color, so the icon faded into it. It now uses the bar's own text color,
as the notifications and appearance buttons do; the glass theme keeps its own._

* Merge pull request #104 from Hiddify-Official/fix/title-case-names. 
  _fix(admin): menu and page names in title case_

* Fix(admin): Send Message in the sidebar (server menu translations) 
  _The sidebar item comes from the server's compiled catalog, not from the
admin UI's JSON: the English .po and .mo get the same text as en.json._

* Fix(admin): Send Message, Config Tester, Text Decoders, SSH Terminal in title case. 
  _The Tools and Manager menu items, their page titles and the Settings
"Show Advanced Settings" switch; the Text Decoders page was titled "Utils"._

* Merge pull request #103 from Hiddify-Official/fix/domain-mode-names. 
  _fix(admin): Domain modes column as Direct, Relay, CDN_

* Fix(admin): domain modes column in their own spelling (Direct, Relay, CDN) 
  _The collapsed summary showed the raw keys; it now uses the same labels as the
expanded tags and the Domain modes filter._

* Merge pull request #102 from Hiddify-Official/fix/category-colors. 
  _feat(admin): proxy categories in their own colours_

* Feat(admin): proxy category colors. 

* Fix(admin): protocol, category, core and mode names in their own spelling. 
  _Protocols were shown in capitals (VLESS, HYSTERIA2, WIREGUARD…) or in
whatever case a text happened to use, and proxy categories as their raw
tags (down:tls_h1, node_configs). They now have one spelling:
- Protocols: VLess, Trojan, VMess, Shadowsocks, Socks, V2Ray, SSR, SSH,
  TUIC, Hysteria, Hysteria 2, WireGuard, Naive, Mieru, AnyTLS, DNSTT,
  Slipstream, MasterDNS, Snell, Telegram.
- Cores: DNS Proxy, HAProxy, Hiddify Core, rust-rpxy-L4, Telegram, XRay
  (Proxies, Base Configs and Templates: columns, filters, editors).
- Modes: Domain L7 Gateway, Domain SNI Gateway, Domain DNS Gateway,
  Multi-Domain Auto Ports, Multi-Domain Static Port, IP-Based, No Inbound
  (English; the quick filter uses the same names as the column).
- Built-in categories by name (Down:TLS_H1, Node Configs, gRPC,
  HTTPUpgrade…); a category an admin typed is shown as written, and the
  stored values do not change.
shared/utils/protocols.ts holds the name maps (and a share link's scheme:
ss, hy2, wg… → its protocol); the Proxies list (column, categories,
filters), the proxy editor and the config tester's viewer use them. The
texts (admin UI and setting labels, all languages) use the same spelling;
link schemes (vless://) and JSON samples stay as they are. The Proxies
page is titled "Proxies", as in the menu._

* Merge pull request #100 from Hiddify-Official/feat/no-emoji. 
  _feat(admin): icons in place of emoji_

* Feat(admin): icons in place of emoji. 
  _The page's own emoji are icons now, chosen for what they stand for:
- Domains row extras: ECH (envelope), resolve IP (search), forced IPs (map
  marker), fronting (ID card), download domain (download), as in the
  domain dialog.
- Custom proxies: split upload / download TLS layers get the upload and
  download icons.
- User form: "unlimited" is an infinity icon (inline SVG; PrimeIcons has none).
- SSH files: no rights at all is a lock icon.
- Language and country pickers: the panel default, an unknown language
  and "other country" get a globe icon (real flags stay).

Kept on purpose: flags, the drawings of Telegram messages (what the bot
really sends), the type emoji that go into config names, and names that
are data (built-in proxy names)._

* Merge pull request #99 from Hiddify-Official/feat/domains-guide. 
  _feat(domains): a one-time spotlight on reordering domains_

* Feat(domains): a one-time spotlight on how to reorder domains. 
  _The first time the Domains page shows two domains or more, a spotlight
loops a small list drawn like the real rows: a finger takes row 3 by its
handle and drags it to the top, the others move down, the numbers stay.
Three steps are lit with it (grab the handle, drag and drop, the order is
saved and configs follow it); "Got it" and it does not come back in this
browser. It follows the page's direction (mirrored in Persian)._

* Feat(domains): icons in place of emoji in the domain dialog. 
  _The TLS modes (Valid, Fake, Reality, DNS, Telegram, ShadowTLS, SS FakeTLS)
have the icons of their badges on the Domains page, in their colours (Fake
orange as there). The Advanced fields have icons too, and their labels
lose the emoji they started with (fronting, download domain, forced IPs,
resolve IP, ECH) in all languages._

* Feat(domains): a roomier, mirrored domain row: type icons, copy, touch drag. 
  _The row used a narrow column for everything, so on wide screens most of
the card was empty while its details were squeezed together:
- The head holds the order, the type's icon, the address with a copy
  button before it, the alias and the TLS badges, with the certificate
  button and the actions at the far side.
- The details (custom proxies, "show configs of", ports, server and
  download domain, fronting) are tiles across the card's whole width,
  one column on a phone.
- The types have their own icons (server, cloud, relay, bolt, link) in
  place of emoji, also in the type picker, the wizard and the dialog (the
  emoji stays for the suggested config names).

The row was kept left-to-right in right-to-left languages, so in Persian
only the text moved: the whole row now follows the page's direction (the
domain name itself stays left-to-right).

The Move up / Move down buttons are gone. The handle drags with a mouse,
and now with a finger or pen too (pointer events: the browser's own drag
needs a mouse), and takes the keyboard (focus it, ↑ / ↓)._

* Merge pull request #110 from Hiddify-Official/fix/apply-title-case. 
  _fix(admin): Actions page names in title case_

* Fix(admin): Apply & Status, Apply Changes, Restart Services, Check Status. 

* Fix(i18n): close the notifications block in five translation files. 
  _Merging dev into feat/notifications lost the "}," that ends the adminV2
notifications block in fr, my, pt, ru and zh: those files were not valid
JSON. The brace is back; nothing else changes._

* Merge pull request #112 from Hiddify-Official/feat/apply-tools-colors. 
  _feat(admin): Actions tools bigger, each in its own color_

* Feat(admin): Actions tools bigger, each in its own color. 
  _Reset Cache (teal), Public ports (pink) and Live connection test (gold), at
normal size; none of them uses an action card's color._

* Merge pull request #113 from Hiddify-Official/feat/theme-icon-sliders. 
  _feat(admin): sliders icon for the top bar's appearance menu_

* Feat(admin): sliders icon for the top bar's appearance menu. 

* Merge pull request #93 from Hiddify-Official/feat/domain-notices. 
  _feat(domains): certificate problems in the notifications_

* Feat(domains): certificate problems and save warnings in the notifications. 
  _Domains whose certificate does not work (getting it failed, its renewal
failed, rate limited, expired, self-signed, missing) show in the topbar
notifications on every page, errors first, from a light
domains-page/problems/ endpoint. The warnings a save answers with (a toast
on the page) also stay there for three days or until dismissed._

* Merge pull request #92 from Hiddify-Official/fix/sub-domain-order. 
  _fix(sub): configs follow the Domains page order_

* Fix(sub): configs follow the Domains page order. 
  _Two things broke the order. Domain.ordering() sorted every panel's domains
together by sort_order, and each Domains page numbers its rows from 0: a
parent's domains interleaved with its nodes'. And the no-inbound proxies
(the nodes' configs, user configs, Telegram web) sat at the first domain,
so hundreds of node configs came between the first domain and the second.
Each panel's domains now stay together, this panel first, and no-inbound
proxies come after the domains' configs._

* Merge pull request #91 from Hiddify-Official/feat/domain-tls-colors. 
  _feat(domains): Reality, Fake and Valid TLS in their own colours_

* Feat(domains): Reality, Fake and Valid TLS in their own colours. 
  _The TLS mode was part of the green domain-type badge ("Direct · Reality")
next to a generic "Decoy TLS" badge. The mode now has its own badge in
place of that one: Reality violet, Fake orange, DNS slate, built-in
fake-TLS servers sky; Valid stays the green certificate badge._

* Merge pull request #90 from Hiddify-Official/fix/domain-add-ip. 
  _fix(domains): Add domain accepts IPv4 and IPv6 addresses_

* Fix(domains): Add domain accepts IPv4 and IPv6 addresses. 
  _The wizard only took names ("That does not look like a domain"), and its
port stripping cut the end off an IPv6 address ("::1"). The API's regex
took IPv6 only when written out in full. Addresses are now checked as
addresses and kept in their standard form (brackets removed, IPv6
shortened)._

* Merge pull request #89 from Hiddify-Official/feat/bot-check-status. 
  _feat(telegram-bot): "Check status" with address and services_

* Feat(telegram-bot): "Check status" shows the server's address and services. 
  _A "🩺 Check status" button in the admin bot's menu (not for agents) answers
with the server's public IP, its country (with the flag), city and
organisation, and the state of the Hiddify services: ✅ active,
⚠️ activating, ❌ failed or not running. Monospaced so the columns line up;
the address lookup is cached for an hour._

* Merge pull request #88 from Hiddify-Official/feat/backup-telegram. 
  _feat(backup): "Save on the Telegram" sends a backup to Telegram_

* Feat(backup): "Save on the Telegram" sends a backup to the admin's Telegram. 
  _With the admin's Telegram linked to the panel's bot, the Backup & restore
page has a "Save on the Telegram" button next to "Save on the server".
The backup is built in memory and sent by the bot with the automatic
backups' caption; no file is kept on the server._

* Merge pull request #87 from Hiddify-Official/fix/config-health. 
  _fix(config-health): test via the domain, explain errors, notify_

* Fix(config-health): test via the panel's domain; explain errors, also in the bell. 
  _The check fetched the subscription from the first domain, which can be the
server's bare IP: its certificate names the server's hostname, so the fetch
failed with an SSL hostname mismatch although nothing was wrong. A domain
name is now preferred; with only an IP the server asks itself without the
certificate check.

Errors get a kind (certificate, timeout, dns, unreachable, http, empty,
core) and the dashboard card explains each one and where to look, with the
technical message (subscription path removed) on demand and wrapped inside
the card. Failed configs get a reason in words. Config health problems also
show in the topbar notifications, errors first._

* Merge pull request #86 from Hiddify-Official/feat/notifications. 
  _feat(admin): panel notices in a top-bar notifications bell_

* Merge branch 'dev' into feat/notifications. 

* Merge pull request #85 from Hiddify-Official/feat/pwa-guide. 
  _feat(admin): animated install guide and Telegram spotlight_

* Feat(admin): Telegram prompt as an animated spotlight. 
  _The dashboard's Telegram prompt shows the bot in a looping chat: its
menu, the users with their usage, a user created from the chat, with
the three steps lit in sync. The install guide waits for the next
visit while the prompt is due, so only one spotlight shows at a time._

* Feat(admin_v2): animated "install as an app" guide on the dashboard. 
  _The install dialog listed two static steps and appeared once per visit on
any page, only when the browser offered an install. Now:

- A looping animation of the browser's own controls shows how to install:
  Safari on iPhone / iPad, Chrome on Android, Chrome on Windows, macOS or
  Linux (PwaInstallGuide.vue). The detected platform comes first; the
  others are one tap away, and the step being shown is lit in the list.
- It opens on the dashboard only (a node: its home), each time the panel
  is opened (once per page load), never when the panel already runs as
  the installed app.
- "Got it" closes it; with "Do not show this again" ticked it stays
  closed. Where the browser can install right away, "Install now" too.
- Strings in all 7 languages (fr, my, pt, ru, zh had none for it).

The user panel gets the same guide (hiddify-user-front)._

* Merge pull request #84 from Hiddify-Official/feat/menu-icons. 
  _feat(admin_v2): coloured menu icons and page title icons_

* Feat(admin_v2): coloured menu icons, and the page's icon before its title. 
  _- Each menu icon gets a vivid colour by what it is (menu-icons.ts), on a
  soft chip of that colour: Donation a red heart, Bug/Feature yellow,
  Users violet, Backup green, … Icons without a colour stay as before.
- PageHeader shows the icon of the page's menu item (found from the
  route, deepest match) before the title, in the same colour; an `icon`
  prop overrides it. All 21 pages that use PageHeader get it._

* Merge pull request #95 from Hiddify-Official/feat/node-ping. 
  _feat(nodes): a Ping panel on each node's card_

* Feat(nodes): a Ping panel on the node's card that pings until it is closed. 
  _A "Ping" button on each node card opens a panel over that card, under its
name: this panel pings the node's server once a second (ICMP, or the time
of a TCP connect to its panel port when ICMP is not possible) until the
panel is closed, with the latest time, min / avg / max / loss, a bar per
answer and the last lines. Each card has its own, so several nodes can be
pinged at once._

* Feat(nodes): "Show more" with the node's live network, CPU and RAM charts. 
  _Each node card has a "Show more" toggle under its buttons that opens the
node's live charts: network up/down, CPU and RAM, drawn like the
dashboard's Node health but for that node only. One feed (the dashboard's
system snapshot, which lists every node) runs every 5 s while a card is
open and keeps 60 samples: the last 5 minutes._

* Merge pull request #96 from Hiddify-Official/feat/node-flags. 
  _feat(nodes): the node's country flag before its name_

* Feat(nodes): the node's country flag before its name. 
  _The Nodes API gives each node's country (ISO code), from its address and
the panel's own MaxMind data (a name is resolved first), kept a day. The
card shows the flag before the node's name, the country's name on hover._

* Feat(admin_v2): panel notices in a topbar bell instead of page banners. 
  _The panel's notices (default domain, SSH password login, …) were banners
above every page.

- A bell in the topbar, next to the account icon, lists them; it is
  shown only while there are notices.
- A blinking red dot while some have not been seen; opening the list
  marks them seen (kept per browser, like dismissals). A notice whose
  text changes counts as new again. New ones are tagged until it closes.
- Each notice can be dismissed from the list, as from the banner; with
  none left the bell goes away.
- The banner component is removed; toasts for toast notices still show.
- Strings in all 7 languages._

* Feat(ip-lookup): add IP lookup functionality and integrate with API. 

* Feat(admin): implement user page customization for admins. 
  _- Introduced `admin_overrides.py` to manage settings that admins can customize for their users, including branding title, support link, language, and custom user page URL.
- Updated the API to allow admins to save their override settings.
- Added a new `UserPageForm` component for admins to edit their users' page settings.
- Enhanced the `MyAccountView` to display and manage user page customizations.
- Updated translations for user page customization features.
- Added unit tests for the new functionality in `test_admin_overrides.py`._

* Feat(proxy): add tcp_protocol_detection_timeout_msec configuration option. 

* Fix(proxy): handle service port conflicts for SNI proxies. 

* Feat(rawhttp): implement safe headers for rawhttp requests and enhance jinja rendering. 
  _- Added a new module `rawhttp.py` to handle browser-like headers for rawhttp requests, ensuring safe transmission behind HAProxy.
- Introduced `safe_headers` function to filter headers based on safety criteria.
- Updated jinja rendering functions to include `rawhttp_headers` for generating headers in templates.
- Enhanced `_jinja_choose_random` function to handle lists and strings more effectively.
- Added unit tests for the new functionality in `test_rawhttp_headers.py` to ensure correctness._

* Fix(hiddify-core): rawhttp header short for the Hiddify app too; choose_random takes a list. 
  _The Hiddify app's rawhttp (sing-box http transport) to an xray rawhttp inbound had the same long header: 5/10 with it, 9/10 short. choose_random split str(list) on commas, so sec-ch-ua-platform was "'Windows']" (or "['Android'") in every ws / httpupgrade / xhttp profile of the Hiddify app._

* Fix(xray): rawhttp configs failed every other connection (or 9 in 10 for VMess) 
  _The fake HTTP request header of rawhttp (xray tcp header type http) carried 15 browser-like headers (~650 bytes). Xray's server reads that header in one go and rejects one that arrives in two pieces ("failed to read request header > malformed MIME header: missing colon: \"Refer\""); a long header often did. Tested from the server: rawhttp vless direct 10/20 and vmess 2/20 before, 20/20 both with the short header (User-Agent, Accept, Connection, plus Host)._

* Merge pull request #79 from Plus98ir/feat/custom-user-page. 
  _Custom user page: any URL (e.g. a hiddify-user-front gh-pages build) as the user page_

* Merge branch 'dev' into feat/custom-user-page. 

* Merge pull request #83 from Hiddify-Official/feat/users-layout. 
  _feat(users): pin and reorder users, wider Usage, animated guide_

* Merge branch 'dev' into feat/users-layout. 

* Refactor: remove deprecated fake-TLS domain handling and update related logic. 
  _- Removed the FAKE_PROXY_MODES as they no longer mirror any domains.
- Updated ProxyPicker and TlsPicker components to reflect changes in proxy selection logic.
- Adjusted domain rules and configurations to ensure SNI proxies are handled correctly without fake domains.
- Updated translations to clarify proxy selection rules.
- Added tests to verify that Telegram MTProxy domains route correctly to telemt's listener._

* Make faketls ss proxy like other sni proxies. 

* Feat(users): pin from the tag circle, Pin in the tag filter, animated guide. 
  _- The pin button beside Edit (and on the phone cards) is gone: the tag
  circle's menu has "Pin" first (no edit button), and a pinned user's
  circle shows the pin before its tags.
- Filter by tag has "Pin" first, with the number of pinned users; it
  combines with tags like any tag (PIN_TAG = -1).
- The users guide shows each feature as a small looping animation of the
  real controls: pin from the tag menu, drag a row up, widen Usage from
  the Name edge (a still frame with reduced motion)._

* Fix(users): reorder within an admin's group; no text selection when resizing. 
  _- Grouped by admin, rows can be dragged again, but only among the users
  of the same admin; a drop into another admin's group is refused with a
  hint. Pinned users still stay on top within each group.
- Resizing the Name/Usage edge selected text across the rows in real
  browsers: the selection starts on the resizer's mousedown, before the
  "resizing" style applies. The mousedown is now prevented (PrimeVue
  still handles it)._

* Fix(users): pinned users stay on top in a column sort; no selection while resizing. 
  _- A column sort (name, usage, expiry, …) sorts the pinned users among
  themselves on top, then the others the same way; the table is lazy then
  and gets its rows sorted (PrimeVue's comparison), the header arrow
  still shows the sort. Grouping by admin sorts as before. The header
  checkbox still picks every user of the filter, not only the page.
- Dragging the Name/Usage edge no longer selects text across the rows
  (user-select off while resizing, any selection cleared at the end)._

* Fix(users): the usage bar follows the Usage column's width. 
  _The usage cell had a fixed width (11rem), so widening the Usage column
left the bar short. The cell now fills the column (at least 8rem), and
the bar fills the cell, wider or narrower._

* Feat(users): pin and reorder users, widen Usage, first-visit guide. 
  _- Pin: a button next to Edit (and on the phone cards) moves a user to the
  top rows; pinned users are tinted, with a line under the last one.
- Reorder: drag a row by its handle; pinned users reorder among
  themselves and the others stay below them (a drag across the two is
  refused with a hint). Works in a filtered or paged view: hidden users
  keep their places. Off while a column sort or grouping orders the rows.
- The order is per admin, on the server: admin_user.users_layout (JSON:
  pinned, order, guide_seen), GET/PUT admins/me/users-layout/, migration
  _v181. It is not part of the admin's synced data.
- Usage column: widened by dragging the Name column's edge (the only
  resize handle); the width is kept per browser.
- A first-visit guide, "Welcome to the new Users experience", shows
  pinning, reordering and the resize; "Got it" closes it for good.
- Strings in all 7 languages._

* Merge PR #80: align ShadowTLS, TUIC and Mihomo templates. 

* Fix(proxy): align ShadowTLS, TUIC and Mihomo templates. 
  _Align ShadowTLS routing and SS2022 keys, export AnyTLS for Mihomo,
preserve Vision flow on encrypted VLESS transports, and negotiate h3
on both sides of TUIC. Disable HTTPUpgrade fast-open and keep hidden
transport helpers out of standalone config tests._

* Merge branch 'dev' of github.com:hiddify/hiddifypanel into dev. 

* Merge pull request #81 from Hiddify-Official/feat/appearance-themes. 
  _feat(admin_v2): appearance menu: language, light/dark and glass themes_

* Fix(admin_v2): light color themes: visible dividers and readable main buttons. 
  _- Light glass set the content border color to white, so table row lines
  (users, admins), section dividers and outlines vanished on the frosted
  white. They get a faint dark line again; the glass cards keep their
  white edge.
- The main button's gradient in light starts from the color's 600 step
  (was a pale 300-ish shade under white text): 600 to 800, white text,
  readable for every color.
- The popup-only border workaround is no longer needed.

Dark mode is unchanged._

* Feat(admin_v2): three dark theme colors: graphite, space gray, dark brown. 
  _- New Smart Caddy colors, each a full palette with its gradient and glow,
  in light and dark: graphite (pencil lead), Apple's space gray, and a
  dark espresso brown.
- Ten swatches now: two rows of five.
- Their names in all 7 languages._

* Feat(admin_v2): every color in both themes, very bright text in dark. 
  _Two themes, light and dark, and each shows every color:

- Light + a color: frosted white glass over the color's glow; dark + a
  color: the Smart Caddy dark glass. The light/dark buttons work with any
  color again (no forced dark, no lock note).
- Dark text is very bright: white for text, 80% white for muted text,
  in every dark mode.
- Light glass: popups and dialogs keep a faint dark border, so the
  choices inside them stay outlined on the frosted white._

* Feat(admin_v2): glass theme swatches, flag-only language button, translucent white text. 
  _- The theme swatches are glass tiles: the color slightly translucent, a
  bright edge and a light sweep across the top.
- The language button shows only the chosen language's flag; its name is
  in the list, the tooltip and the aria label.
- Every dark mode (the Hiddify theme's and the Smart Caddy colors) writes
  text in translucent white: 92% for text, 64% for muted text, instead of
  grey (variables/_dark.scss)._

* Fix(admin_v2): Smart Caddy themes as in the original, white text, visible menu icon. 
  _- A color theme is PR #64's Smart Caddy look again: always dark (the
  light glass variant is gone). Light/dark is the Hiddify theme's
  choice; with a color theme the two buttons are disabled with a note.
- Dark glass sets white text (and 72% white for muted text), so labels,
  the menu and tables read on the translucent cards.
- The palette button stays visible while its menu is open: the active
  style uses the topbar's own text color instead of the primary color,
  which vanished on the primary-colored bar._

* Feat(admin_v2): one appearance menu: language, light/dark and Smart Caddy themes. 
  _Builds on the Smart Caddy theme: its colors become the themes of one
appearance menu in the topbar, next to the admin's language and light or
dark mode, instead of a second palette button.

- The language is one control: the flag and name of the language in use;
  a click lists the others (saved to the admin's account, the page
  reloads in it).
- Light or dark stays a choice of its own. Smart Caddy is no longer
  always dark: a light variant (frosted white glass over the color's
  glow) joins the dark one, so a color switches the whole page to the
  glass theme in either mode. "Hiddify theme (default)" switches back.
- _theme-caddy.scss: the color palettes apply in both modes, the glass
  rules are shared, and dark and light set their own surfaces; map keys
  quoted and sass:list used, so it compiles without warnings.
- The theme strings in all 7 languages._

* Feat(admin_v2): optional Smart Caddy theme in seven colors. 
  _A palette button in the topbar opens seven swatches (red, pink, orange, yellow, green, blue, purple). Picking one switches to the Smart Caddy look in that color: dark glass cards over a colored glow and gradient buttons. "Hiddify theme (default)" switches back. The panel's own look stays the default, and the choice is kept per browser._

* Merge pull request #82 from Hiddify-Official/feat/backup-caption. 
  _feat(backup): clearer Telegram backup message, no IPv6 link_

* Fix(backup): show only the link titles, not the IP or domain. 
  _The titles (Secure IPv4, Secure Domain, …) are the links; the address
after each one is no longer shown._

* Feat(backup): name each link's host, add panel and time, not-secure last. 
  _- Each line shows the domain or address it opens, so several domains
  no longer read as identical "Secure Domain" lines.
- A header names the panel (branding title, else HiddifyManager), its
  version and the backup time.
- The not-secure IPv4 link comes last: the secure ones are the ones to
  open, and the first kept under the 1024-character caption limit._

* Feat(backup): Telegram backup message: 🔒 for own links, no IPv6 link. 
  _- Secure links to the server's own IPv4 or domain (and relays) use 🔒;
  CDN links keep 🔐.
- IPv6 admin links are no longer sent: they do not open from most
  networks._

* Feat(acme): add deadline handling for certificate issuance and renewal. 

* Feat(clean-ip): introduce OperatorIpEditor component for managing IP and operator pairs. 
  _- Added a new OperatorIpEditor component to handle the input of IP addresses and their associated operators.
- Updated CleanIpView and DomainDialog to utilize the new OperatorIpEditor for better user experience.
- Refactored mergeCdnIp function to accommodate the new operator handling logic, including the use of "OTHER" for operators without specific addresses.
- Enhanced utility functions for parsing and serializing operator IPs.
- Updated translations for operator-related terms in both English and Persian._

* Custom user page: Settings > user_page_url (any static site or GitHub folder, e.g. a hiddify-user-front gh-pages build) served on the user's link, with the panel contract in window.__HIDDIFY__ 

* Merge pull request #76 from Plus98ir/feat/config-health. 
  _feat: config health — every config tested from the server every 6 hours, dashboard card, Telegram alert_

* Merge branch 'dev' into feat/config-health. 

* Merge pull request #77 from Plus98ir/feat/reality-sni-watch. 
  _feat(reality): REALITY SNI watch — find filtered SNIs from Iran and switch to a spare (by hand or automatically)_

* Feat(clean-ip): REALITY SNIs card — status per ISP, spares, switch, automatic switch, history. 

* Reality watch: switch only to a site REALITY really works with (a test connection through a throwaway xray server and client) 
  _TLS 1.3 + h2 (is_domain_reality_friendly) is not enough: www.microsoft.com passes it, but REALITY's handshake through it fails, so every client would break after the switch. Tested on the server: paltalk, speedtest, samsung work; microsoft does not._

* Reality watch: apply configs after a switch (rpxy-l4 routes port 443 by SNI and kept the old name) 

* Feat(reality): REALITY SNI watch — find filtered SNIs from Iran and switch them to a spare. 
  _The full clean IP test (run on a device in Iran) also opens a TLS connection to this server with each REALITY SNI and each spare SNI, the way a REALITY client does; SNI filtering cuts it, whatever the address. The panel files the result per ISP (only when the server answered with its own name). A filtered REALITY SNI can be switched to a spare that worked there and suits REALITY (TLS 1.3 + h2, checked from the server): by the admin, or by itself when reality_sni_auto is on (_v180). GET/PUT clean-ip/reality/, POST clean-ip/reality/<id>/switch/ (super admins)._

* Merge pull request #74 from Plus98ir/feat/clean-ip-scanner. 
  _feat(admin_v2): clean IP scanner — find Cloudflare IPs that work on each ISP and save them for it_

* Feat(clean-ip): full test with a real upload, through a one-day command. 
  _Some ISPs cut a connection after ~1.3 KB of upload. A browser can not test that (it can not pick the TLS name for an IP, and its own handshake is ~0.6 KB), so the page makes a one-day command (curl … | python3 - / irm … | python -). It serves a standard-library Python script that tests each Cloudflare IP with TLS (the CDN domain as SNI) and an upload of the chosen size, then reports the working IPs; the panel saves them for the ISP the report comes from (MaxMind), merged like the page does. The page shows each run as it arrives. The token can only add IPs to one CDN domain, for 24 h._

* Feat(admin_v2): clean IP scanner — find Cloudflare IPs that work on the admin's ISP and save them for that ISP. 
  _The panel's server is abroad and can not test the internet in Iran, so the scan runs in the browser of whoever opens the page: random IPs from Cloudflare's ranges, a TLS request to each (a quick TLS error = the IP answers, no answer = blocked; checked against a real upload test: 58 of 60 IPs agree). The panel tells the page which ISP it is on (GET clean-ip/network/, MaxMind as for subscriptions), and the best IPs go into a CDN domain's CDN IP field as "IP SHORT" pairs, keeping other ISPs' pairs: Hiddify then gives each user the IPs of their own ISP. Tools › Clean IP scanner._

* Merge pull request #70 from Plus98ir/perf/panel-compression. 
  _perf(haproxy): gzip the panel and cache its hashed build files_

* Enhance routing configuration with caching and compression. 
  _Updated compression types and added static file caching rules._

* Perf(haproxy): gzip the panel's text responses and let browsers keep the hashed build files. 
  _Admin V2's main bundle (1.35 MB) was sent uncompressed with Cache-Control: no-cache, so every visit downloaded it again; on a slow connection the panel's few request threads were held by these files. Text is gzipped now, and the build's hashed files (static/admin-v2/assets, monaco/<hash>/) are cached as immutable. The live channel (text/event-stream) is not compressed._

* Merge pull request #78 from Hiddify-Official/feat/donation-wallets. 
  _feat(donation): one wallet list, new addresses, clearer dialog_

* Feat(donation): one wallet list, new addresses and a clearer donate dialog. 
  _The wallet addresses were copied into the Donation.description text of
every language, and five of the seven copies still listed old wallets.
The classic modal's TON copy button also copied another address than the
one it showed.

- The wallets live once in hutils/donation.py (Bitcoin, Tether BEP20,
  Tron, Litecoin, Gram/TON); the translations only mark where they go.
  The admin_v2 menu sends them as data and the classic modal renders them
  from the same list.
- The donate dialog shows each coin's icon, its network, the full
  address with a copy button beside it, a QR code, and a hint to send
  only on the shown network.
- A catalog compiled before this change still has the old list in its
  text: the dialog drops it and shows the new list in its place._

* Introduced a users_only parameter to quick_apply_users to optimize user updates without reloading xray. 

* Merge pull request #60 from Plus98ir/fix/bot-links. 
  _fix(telegram): give the same user and subscription links as the panel_

* Fix(telegram): give the same user and subscription links as the panel. 
  _The bot built its own links: the user page had no #<name> and the subscription was auto/ with no name, unlike the links the panel copies. Now the user page is <home>#<name>, the subscription <home>sub/?asn=unknown#<name> and the Hiddify import uses <home>#<name>. The Mini App buttons keep the bare page URL (Telegram adds its own data after #)._

* Merge pull request #61 from Plus98ir/fix/user-apps-api. 
  _fix(user api): app list failed on iOS and "all"; v2rayN shown as V2RayNG_

* Fix(user api): app list failed on iOS and "all"; v2rayN shown as V2RayNG. 
  ___get_loon_app_dto() returned nothing, so the iOS list and platform=all failed validation (None in list[AppSchema]). v2rayN used the v2rayNG title and got no icon. The Linux check had an operator-precedence mistake._

* Merge pull request #63 from Plus98ir/fix/full-width. 
  _fix(admin_v2): pages take the whole width on wide screens_

* Fix(admin_v2): pages take the whole width on wide screens. 
  _Sakai's rule pinned .layout-main to 1504px and centered it above 1960px, so 2K/4K screens showed large empty sides._

* Merge pull request #65 from Plus98ir/fix/sub-domain-order. 
  _fix(sublink): the subscription follows the Domains page order_

* Fix(sublink): the Domains page order had no visible effect on the subscription. 
  _The Domains page says the first domain comes first in configs, but the list was grouped by
proxy, so reordering domains only moved links inside each proxy's group; proxies came in the
database's order, ignoring their sort_order. Profiles now go domain by domain (in the page's
order), each domain's proxies by sort_order; IP-mode and no-inbound proxies, which merge
their domains, stay whole at their first domain.
Checked: the same 146 links (set diff empty), now following the domain order; Hiddify 4.1
and 5.0 profiles parse._

* Merge pull request #66 from Plus98ir/fix/dark-mode-css. 
  _fix(admin_v2): two dark-mode rules applied to the whole page_

* Fix(admin_v2): dark mode turned the whole page's text green / avatar-colored. 
  _In scoped CSS, ":global(.app-dark) .x" compiles to ".app-dark {}": Vue drops what follows :global(). Opening the dashboard (TrendChip) set color: green-400 on <html class=app-dark>, and the admins page set the avatar color. Writing the ancestor as is keeps it unscoped and the rest scoped._

* Merge pull request #59 from Hiddify-Official/feat/nodes-page-few-nodes. 
  _feat(admin_v2): make the nodes page useful with only a few nodes_

* Feat(admin_v2): make the nodes page useful with only a few nodes. 
  _With up to three nodes the page left most of the row empty and hid each
node's numbers behind "More information".

- Each card shows its details (usage report, today's traffic and online
  users, last message each way) inline when there are three nodes or fewer.
- An "Add node" tile fills the empty space in the row.
- The summary bar adds today's traffic and online users of all nodes._

* Config health: a subscription that could not be fetched (a reload right then) is tried once more. 

* Config health: the second chance runs the subscription again (rerun() needs the page's form of each config) 

* Config health: test a failed config once more 30 s later (the cores reload when a domain is saved or configs are applied) 
  _A check that ran while an admin saved a domain reported every config of that domain as broken (tested on a panel: 42 Cloudflare configs failed during the reload, 0 a minute later). Only configs that fail twice are reported._

* Feat(dashboard): config health card (each app's working configs, the broken ones, Check now) 

* Config health: test through Cloudflare's 204 (not Google, often sent through WARP), two requests per config, skip the status line. 

* Feat(config-health): test every config of the subscription from the server every 6 hours. 
  _Runs the config tester on one active user's subscription as the Xray apps and the Hiddify app get it, keeps the last result (GET/POST /api/v2/admin/config-health/, super admins) and tells the super admins on Telegram when configs break that worked before. A config that fails from the server itself never works for anyone._

* Merge pull request #58 from 2Grey/fix/legacy-admin-redirect-path. 
  _fix(admin): preserve proxy path in legacy redirects_

* Fix(admin): preserve proxy path in legacy redirects. 



## v14.0.5 (2026-10-20)

#### Other

* Chore: update subproject reference in user_front to latest commit. 



## v14.0.4 (2026-10-20)

#### Other

* Feat(network): add fallback fake sites for decoy domains and enhance random domain selection logic. 

* Feat(backup): enhance Telegram backup captions with HTML formatting and clickable links. 

* Feat(backup): introduce backup retention policy and enhance backup functionality. 

* Feat(protocols, settings): enhance hover behavior for reinstall indicators and add Persian font support. 

* Merge branch 'dev' of github.com:hiddify/hiddifypanel into dev. 

* Merge pull request #54 from saeed-jalilian/feat/shared-cert-prefer-ip-proxy-domain. 
  _feat(tls): prefer the cert of a domain with an IP-based proxy attached as the shared cert_

* Feat(tls): prefer the cert of a domain that has an IP-based proxy attached as the shared cert. 

* Fix(tls): do not pick a subscription-only domain's cert as the shared cert of IP-based proxies. 

* Merge pull request #50 from davodm/fix/wireguard-server-ipv4-only. 
  _fix(wireguard): skip IPv6 in the server config when the kernel has no IPv6_

* Fix(wireguard): skip IPv6 address, ip6tables and peer IPv6 when the kernel has no IPv6. 
  _wg-quick failed with 'ipv6: IPv6 is disabled on this device' on IPv4-only
servers (disable_ipv6=1), leaving hiddifywg down. Gate the IPv6 parts of the
server template on ctx.hconfig.ipv6_enabled, like haproxy/xray/rpxy-l4 do._

* Merge pull request #55 from 2Grey/fix/admin-legacy-navigation. 
  _fix(admin): resolve missing legacy navigation links to Admin V2_

* Fix(admin): resolve absent legacy navigation views to Admin V2. 

* Merge pull request #56 from 2Grey/fix/telegram-broadcast-multipart. 
  _fix(telegram): preserve multipart data when sending broadcasts_

* Fix(telegram): send broadcast text and images as multipart. 

* Merge pull request #57 from 2Grey/fix/users-last-online-timezone. 
  _fix(users): include timezone offsets in last-online timestamps_

* Fix(users): include UTC offsets in last-online timestamps. 



## v14.0.3 (2026-10-20)

#### Other

* Merge branch 'dev' of github.com:hiddify/hiddifypanel into dev. 

* Feat(admin): implement legacy dashboard redirection in debug mode. 

* Feat(apply): enhance quick_apply_users to handle domain changes. 

* Feat(admin): implement legacy dashboard redirection in debug mode. 



## v14.0.2 (2026-10-18)

#### Other

* Fix(proxy): ensure download leg handling for non-xHTTP transports. 

* Refactor(finalmask): streamline finalmask handling in templates. 

* Feat(telegrambot): improve admin and user linking logic. 

* Feat(platform): enhance VLESS and HTTPUpgrade support for Mihomo compatibility. 
  _- Updated VLESS protocol handling to include additional app versions and features.
- Improved error messaging for VLESS encryption requirements based on Mihomo version.
- Enhanced HTTPUpgrade compatibility notes for Mihomo 1.19.32 with Xray.
- Refactored finalmask handling in templates to treat it as an object instead of a string._



## v14.0.1 (2026-10-18)

#### New

* Add search for user in config tester. 

#### Fix

* Redirect to another domain after status. 

* Edit button in ssh. 

* Error of mtproxy when no domains exist. 

* Download in sublink. 

#### Other

* Feat(telegrambot): enhance bot functionality with user notifications and new API endpoints. 
  _- Updated dependencies in `pyproject.toml` to include `pillow` and `segno`.
- Added a scheduled notification feature for users nearing package expiration.
- Introduced new API resources for Telegram app integration.
- Refactored existing bot handlers and removed deprecated response handling.
- Improved user and admin interaction through enhanced command handling and status updates._

* Improve telegram bot support. 

* Fix(apply): improve scroll behavior to ensure run panel visibility. 

* Feat(apply): streamline certificate refresh process across components. 
  _- Replaced commander calls with hiddify.quick_apply_users() for refreshing core configurations after certificate changes.
- Ensured immediate application of changes in DomainAdmin and domains_page_api.
- Added a dedicated function to handle core updates after domain modifications._

* Refactor(crypto): update SSH key generation to use temporary directory and remove DSA key type. 



## v14.0.0 (2026-10-18)

#### New

* Advancced cert management and deprecate nginx and acme.sh. 

* Add telegram webproxy. 

* Add quick enable of disabled settings. 

* Improve node registeration. 

* Add advanced config tester. 

* Add wiregaurd proxy generator. 

* Add snell v4 and v6. 

* Add domain ip in domain wizard. 

* Add wiregaurd by hiddify-core. 

* Add extra information in the user row, refactor mobile view, add easy click for change limits, add persian date for exact finish time. 

* Add state for filters in views, make a deep link, fix tranlstions. 

* Add finalmask support. 

* Add psiphone and tor backend. 

* Add cpu   core and ram info in the chart. 

* Rewrite log and actions into new interface. 
  _- Removed the old ActionsView component and integrated its functionality into the new ApplyView.
- Introduced a new API for managing apply actions, including apply, install, update, and restart.
- Added components for displaying logs and running actions with live progress tracking.
- Updated routing to redirect from the old actions path to the new apply path.
- Enhanced user interface with new dialogs for log viewing and action confirmation.
- Improved error handling and user feedback mechanisms throughout the apply process._

* Add domain ip extraction. 

* Redesign backup page, integrate Telegram bot functionality. 
  _- Added support for linking admin accounts to the panel's Telegram bot, enhancing communication and notifications.
- Introduced a new component for Telegram connection management, including a QR code for easy linking.
- Implemented a prompt for admins to connect their Telegram accounts if not already linked.
- Updated the admin account view to display the Telegram connection status and provide options for reconnection.
- Enhanced the dashboard with a Telegram prompt for better user engagement.
- Added API support for managing Telegram connection states and notifications.
- Improved translations and UI elements to reflect the new Telegram features._

* Add domain management features. 
  _- Introduced a new API for managing domains, including listing, creating, updating, and deleting domains.
- Added components for domain management, including a wizard for adding domains and a dialog for editing existing domains.
- Implemented certificate progress tracking and validation for domain certificates.
- Enhanced user experience with improved form validation, error handling, and feedback mechanisms.
- Added support for custom proxy configurations and domain-specific settings.
- Updated translations and UI elements to reflect new domain management features._

* New user management features. 
  _- Added user management view and dialog components for creating and editing users.
- Introduced API integration for user data handling, including listing, creating, updating, and deleting users.
- Implemented user status and mode management with appropriate UI elements.
- Enhanced user experience with improved form validation and feedback mechanisms.
- Added support for sharing user links via QR codes and direct links._

* New admin page. 

* Better integration with the old panel. 

#### Fix

* Domain bug. 

* Reality L7 inbounds, cert/fingerprint defaults, xray driver and admin limits Attach Reality domains to xhttp/grpc server proxies, add _v176 to re-enable Reality after upgrade, default Reality fingerprint to chrome when uTLS is none, read xray protocol/flow from generated config, and fix restore migrations, sublink commas, haproxy proto None, and admin user-limit checks on enable. 

* Cert issue in sni domain. 

* Prevent admins from being their own parent in admin hierarchy and update validation logic for self-patching. 

* Admin permission security issue. 

* Enhance HAProxy certificate handling by ensuring proper addition to crt-list and refining payload processing in haproxy_api. 

* Deleted user username. 

* Implement watchdog mechanism for stream monitoring and enhance log handling during panel restarts. 

* Enhance URL handling for IPv6 addresses and improve logging error handling. 

* Update log file paths for consistency across the application. 

* Update lock file path in apply_api.py for consistency. 

* Update ECH configuration handling in TLS templates to prioritize extra configuration over existing settings. 

* Add remarks for usage and package status in proxy configuration template. 

* Websocket host issue. 

* Backup from 13 to 14. 

* Adding a domain fails with "Cloudflare error: Missing required argument: 'ttl'" whenever a Cloudflare token is set. 

* IP-mode proxies (Hysteria2/TUIC) ignore the domain's "Resolve IP" switch. 

* Update IP-based proxy logic to include relay domains for validation. 

* Telegram proxy. 

* Update admin menu structure to include tools at the end for consistency. 

* Bug. 

* Bug. 

* Handle exceptions when retrieving Telegram usage data in TelemtApi. 

* Hiddify version. 

* Hysteria and vmess quic. 

* Update TLS handling in _skips_hiddify_client_tls to include 'snell' protocol for improved compatibility. 

* Remove unused ports settings. 

* Improve form validation logic to allow unrelated changes when some fields are invalid. 

* Content-hash the prebuilt Monaco copy. 
  _Same cache problem the content-hashed Vue assets fix: the prebuilt Monaco is copied
from node_modules outside Rollup, so its files kept stable URLs (monaco/vs/...).
After an update a browser or CDN cache could keep serving an old loader.js /
workerMain.js against the new UI and break the editor.

- vite.config.ts: copy the tree to monaco/<content-hash>/vs — the hash covers exactly
  the files that are copied, so it is stable across builds and only changes when the
  Monaco content does
- v2_view.py: resolve the hashed directory (falls back to monaco/vs for old builds)
  and pass it to the shell
- admin_v2.html: expose it as window.__MONACO_BASE__
- monaco.ts: prefer window.__MONACO_BASE__ over deriving the path from the entry chunk
  URL; dev flow and old-shell fallback unchanged
- client.ts: declare __MONACO_BASE__ on Window_

* Uuid not restored. 

* Ipv6 enabled configs. 

* Change bug. 

* Outbound issue. 

* Domain menu issue. 

* Fix panel icon in v2 paths. 

* Add node configs to sing-box based clients. 

* Cli. 

* Update finalmask handling in VLESS template. 
  _- Modified the VLESS template to ensure the finalmask is processed as compact JSON when set.
- Corrected the assignment of the flow parameter to properly assign the value from the configuration._

* Simplify CDN IP validation in domain management. 
  _- Removed unnecessary condition for CDN IP in the DomainDialog component, ensuring it is displayed for all non-sublink modes.
- Updated backend validation to eliminate the restriction on specifying CDN IP for direct mode, improving flexibility in domain configuration._

* Quick  setup. 

* Improve error handling in Node API client. 

* Node api. 

* Backup. 

* Update TLS layer handling for raw HTTP, WS, and HTTPUpgrade transports. 

* Pass base_cmd to background commander thread so commands actually run. 
  _When commander() is called with run_in_background=True (the default), the
background command was never executed. The thread was created as
`threading.Thread(target=cmd_in_back, daemon=True)` without forwarding the
constructed `base_cmd`, so `cmd_in_back(cmd)` was invoked with no arguments
and raised before subprocess.Popen ever ran:

    TypeError: cmd_in_back() missing 1 required positional argument: 'cmd'

Forward base_cmd to the thread via args=(base_cmd,)._

* Sanitize shell/subprocess call in run_commander.py. 
  _The run_commander
Addresses CWE-78_

* Standardize default TLS layer to 'http' across various components. 

#### Other

* Feat(apply): enhance admin link handling and UI updates. 
  _- Introduced AdminLink interface to manage secure and insecure admin URLs.
- Updated RunPanel component to display admin links with security status and copy functionality.
- Improved user experience by showing relevant links after apply/install processes.
- Added translations for new link-related messages in multiple languages._

* Feat(apply): implement preferred admin link redirection after domain changes. 

* Fix(apply): update CORS handling in ApplyLogApi to ensure proper log access during apply/install processes. 

* Feat(apply): add skipConfirm prop to ApplyRunDialog for immediate execution. 

* Refactor(domains): improve RTL handling and enhance DomainDialog functionality. 

* Enhance telegram links rendering. 

* Feat(config-tester): update application selection and user agent handling. 
  _- Replaced user agent selection with an application dropdown in the ConfigTesterView for better clarity.
- Introduced a new App type to manage application-specific user agents.
- Updated backend API to validate the selected application and adjust request handling accordingly.
- Enhanced user agent parsing logic to accommodate new application formats and improve error handling for unsupported formats.
- Added translations for the new application selection feature in English and Persian._

* Sync haproxy ssl during upgrade. 

* Feat(proxy_v3): enhance rendering and parsing logic for Clash YAML and JSON. 
  _- Improved the handling of Clash YAML by adding structured parsing to display pretty JSON in the preview dialog when JSON5 parsing fails.
- Updated the RenderSectionResult model to include a skip_reason for better context on skipped sections.
- Enhanced the rendering logic to conditionally return pretty JSON or the original rendered output based on formatting checks.
- Adjusted the HTTP upgrade template to conditionally skip based on the server core type._

* Feat(admin): enhance user management limits with new activation checks. 
  _- Added methods to check for room to activate users and handle user limits more effectively.
- Updated validation logic in UserAdmin and API endpoints to respect max active users during user activation.
- Improved clarity in method documentation for better understanding of user limit constraints._

* Refactor(ui): update layout padding and enhance DomainDialog component functionality. 
  _- Adjusted padding properties in the main layout SCSS for improved responsiveness.
- Modified DomainDialog to use async component loading for Json5Editor and added mobile menu handling on dialog visibility changes.
- Updated DomainsView to conditionally render DomainDialog based on visibility state.
- Enhanced translations for showDomainsHint in English and Persian to clarify usage requirements._

* Fix(admin): improve user limits handling by adding default values for max users and active users checks. 

* Feat(proxy_v3): implement allowlist for panel routing to bypass blocking for specified domains and IPs. 

* Fix(proxy_v3): update user agent parsing and protocol templates for Hiddify and Sing-box compatibility. 

* Fix(proxy_v3): enhance REALITY download leg validation logic. 

* Refactor(node): streamline panel mode handling and remove deprecated configurations. 
  _- Introduced a new `panel_mode` function to determine the current panel mode (`child`, `parent`, or `standalone`).
- Updated references in various modules to utilize the new `panel_mode` function.
- Removed deprecated configurations related to panel mode from `ConfigEnum` and adjusted related logic in admin views and API endpoints.
- Enhanced clarity and maintainability of the codebase by consolidating panel mode checks._

* Feat(proxy_v3): add Hysteria and Tuic protocol templates with SNI and insecure handling. 

* Fix(proxy_v3): handle optional WireGuard client configuration gracefully. 

* Fix(proxy_v3): update VLESS encryption handling for Hiddify 5+ compatibility. 

* Fix(proxy_v3): ensure tls_layer function is called in xhttp templates for consistent TLS handling. 

* Refactor: update desktop detection logic to use matchMedia for improved responsiveness. 

* Merge branch 'dev' of github.com:hiddify/hiddifypanel into dev. 

* Merge pull request #48 from Survivor-viper/fix/xhttp-download-tls-http. 
  _fix(proxy_v3): keep TLS on xhttp download leg when download_tls_layer is empty (#5591)_

* Refactor tls_layer assignment to use default filter. 

* Fix(proxy_v3): keep TLS on the xhttp download leg when download_tls_layer is empty. 
  _hiddify-core/client/tls/tls_http.j2 used `tls_layer is defined` to decide
whether the layer was passed in. It is included from the xhttp stream with
`{% with tls_layer=proxy.download_tls_layer %}`, and download_tls_layer=None
means "same as upload". `{% with tls_layer=None %}` still makes the variable
*defined*, so `None or "http"` gave "http" and the download leg was rendered
with no tls block -- a plain-HTTP stream to port 443 that breaks immediately
(the "closed pipe" download handshake error in #5591).

Use a truthiness test, matching the sublink template
(sublink/uri/security/tls_http.j2), so None falls back to the upload layer._

* Refactor: simplify download handling in proxy domain validation and update xHTTP download settings template for improved clarity. 

* Feat: implement download/upload differentiation in proxy configurations, enhancing xHTTP settings and TLS handling for improved domain management. 

* Feat: add Tor availability check and user notifications in outbound configurations, enhancing error handling and user experience. 

* Feat: enhance support for Trojan in REALITY configurations, updating documentation and validation logic for proxy protocols. 

* Feat: enhance ECH support in proxy configurations, adding per-domain toggles and improving TLS handling for various protocols. 

* Chore: update subproject reference for user front module. 

* Feat: integrate user front module with build and deployment processes, including new Makefile targets and GitHub Actions updates. 

* Refactor: introduce PEM normalization for certificate handling and improve error logging in write_files. 

* Feat: add support for Clash Meta configuration in proxy_v3, including new types and templates for client protocols and streams. 

* Proxy_v3: the reality_enable setting has no effect (domain_mode_config_map key never matches the stored modes) 

* IPVar.merge drops addresses, so the domain field cdn_ip (forced connect address) has no effect in 13.x. 

* API v2: users of sub-admins appear in GET /admin/user/ but GET/PATCH/DELETE /admin/user/<uuid>/ on them return 403. 

* Feat: implement broadcast feature for sending messages via Telegram bot, including UI components for message composition and recipient selection. 

* Add  new wiregaurd output model .conf and .zip in case of multiple. 

* Proxy_v3 small correctness bugs: alpn_helpers treats {} as "filter by hconfigs", and TemplateVersion.__ne__ against a string is always True. 

* Usage accounting: node usage is silently dropped when the usage lock is busy, and admin/update_user_usage runs the accounting without the lock. 

* Usage drivers lose or mislabel traffic: WireGuard rx/tx swapped and counter resets dropped, telemt zero baseline discarded, 

* Tls_store_sync: a valid Let's Encrypt IP certificate for an IPv6 address gets valid_cert=False (SAN compared as a string) 

* "Online yesterday" and average online stats are multiplied by the number of nodes. 

* Feat: implement UniqueTags class for managing unique outbound tags across configurations. 

* Support short link directly in haproxy deprecating nginx. 

* Deprecate custom port for tls and http globally. 

* Feat: improve ApplyView functionality by adding run panel visibility control and enhancing user interaction with running actions. 

* Feat: enhance Telegram proxy functionality by adding support for web proxy and updating configuration options. 

* Feat: add PWA support with manifest and icons for improved installation experience. 

* Feat: implement PWA installation dialog and related functionality for enhanced user experience. 

* Refactor: streamline Telegram web proxy template logic for improved clarity and efficiency. 

* Feat: enhance UI components with improved layout and accessibility features and fix domain download mode. 

* Feat: enhance Telegram proxy support with new templates and configuration updates. 

* Feat: add Persian translations for SSH terminal features and related utilities. 

* Feat: implement read-only mode for users and admins on child nodes, enhancing UI and API to reflect parent panel management. 

* Feat: add Cloudflare ECH configuration support in TLS templates. 

* Imporove telegram proxy support. 

* Speed up apply configs, and cache managemnt. 

* Move firewall to database. 

* Speed up dump config by removing users. 

* Feat: implement node synchronization status tracking and UI components. 

* Feat: enhance Telemt API integration with new user management and usage tracking. 

* Feat: enhance WebSocket handling and improve translations. 

* Feat: new add advanced full ssh terminal with file editor and multi ssh command runner. 
  _- Integrated SSH functionality into the admin interface, allowing users to connect and manage SSH sessions.
- Implemented SSH session handling with support for terminal output and command execution.
- Added components for file editing and output viewing, enhancing user experience.
- Introduced a vault for securely storing SSH credentials and configurations.
- Updated routing to include SSH-related endpoints in the ASGI application.
- Enhanced the admin menu to include SSH tools and utilities._

* Refactor: update deleted filter checks to use isnot for consistency. 

* Feat: big change, stream support no more pulling.... 
  _- Added ASGI support by introducing `hiddifypanel/asgi.py` and `hiddifypanel/asgi_types.py`, allowing the application to handle asynchronous requests.
- Updated WSGI application to use the new ASGI builder.
- Implemented live channel features in the admin interface, including a new `live.ts` module for managing live data streams and a `WsTestDialog` component for WebSocket testing.
- Enhanced database connection pooling options to improve performance under load.
- Updated dependencies in `pyproject.toml` to include `a2wsgi`, `websockets`, and `httpx` for better async handling._

* Make sure the proxies will not have a same tag in the server side. 

* Feat: enhance user registration handling in node-parent communication. 
  _- Introduced a new API endpoint for registering users that the parent does not have, allowing for improved synchronization of user data.
- Updated the registration logic to handle user UUIDs more effectively, ensuring that only missing users are sent to the parent.
- Enhanced the RegisterInputSchema to include user UUIDs and added corresponding handling in the registration process.
- Improved error handling and logging for user registration failures, aiding in better monitoring and debugging._

* Make async node registration. 

* Feat: improve node registration error handling and logging. 
  _- Enhanced the NodeRegisterError class to include additional context such as the side of the failure and registration ID.
- Updated error handling in the registration process to provide more detailed feedback on failures.
- Introduced a new logging mechanism to trace registration steps and errors, aiding in debugging and monitoring.
- Added translations for new error messages related to node registration failures._

* Feat: enhance parent-child registration logic in RegisterWithParentApi. 

* Feat: implement config tester job management and event handling. 
  _- Added new API endpoints for managing config tester jobs, allowing for job creation, retrieval of events, and cancellation.
- Introduced types for events and job pages to standardize data handling.
- Enhanced the config tester functionality to support asynchronous job processing and event streaming.
- Updated the client-side components to handle editable JSON structures and improved user interaction in the config tester view._

* Feat: add logging for user application and command execution in hiddify.py and run_commander.py. 

* Better persian support. 

* Fixed bug in progress bar persian. 

* Feat: enhance domain ordering and caching in various components. 

* Feat: implement WARP address filtering in IP retrieval functions. 

* Faster outbound apply. 

* Faster apply users. 

* Feat: add support for Telegram MTProxy (telemt) including configuration and server driver. 

* Feat: add ApplyRunDialog component for running apply actions in a dialog; update ApplyNotice to utilize the new dialog and enhance user experience. 

* Feat: improve backup functionality for custom proxies, including unique slug generation and restoration of built-in proxies. 

* Refactor: replace CodecPanel with LiveCodecPanel for real-time encoding/decoding; remove unused CodecPanel component. 

* Merge branch 'dev' of github.com:hiddify/hiddifypanel into dev. 

* Merge pull request #44 from AnonymousContributorAlpha/vite-monaco-hash. 
  _fix: content-hash the prebuilt Monaco_

* Feat: enhance Persian support; enhance user metrics with active user count. 

* Add admin customizable lang. 

* Restore trojan httpupgrade and xhttp. 

* Feat: add reset all functionality for built-in proxies and enhance custom proxy list view with quick filters. 

* Link public port to the custom proxy. 

* Redirectspeed test page. 

* Improve domain page. 

* Ignore vless encryption from old backup. 

* Speed up domain page. 

* Refactor: update TCP/UDP port handling in ClientProxyDomainVar. 
  _- Enhanced the logic for determining TCP and UDP ports based on proxy mode.
- Clients now connect to the domain's gateway port when applicable, improving routing accuracy._

* Refactor: r update public ports logic. 
  _- Updated the all_public_ports function to include SSH in the list of custom proxies.
- Adjusted related comments and cleaned up unused code in various files._

* Improve backup / restore. 

* Feat: enhance domain validation in settings. 
  _- Added a new function `domains_taken_by_others` to check for domain names already in use, excluding the current fake-domain row.
- Updated the domain validation logic in `SettingAdmin.py` to utilize the new function, improving the accuracy of domain availability checks._

* Merge pull request #39 from AnonymousContributorAlpha/vite-manifestation. 
  _refactor: add vite manifestation_

* Refactor: add vite manifestation. 

* Merge pull request #38 from AnonymousContributorAlpha/icon-v2. 
  _fix: fix panel icon in v2 paths_

* Merge pull request #42 from AnonymousContributorAlpha/node-configs. 
  _fix: add node configs to sing-box based clients_

* Merge pull request #41 from AnonymousContributorAlpha/user-id. 
  _feat: added user id to admin/v2 users page_

* Feat: added user id to admin/v2 users page. 

* Feat: add finalmask support to hiddify-core. 
  _- Included the finalmask snippet in endpoint_general, outbound_general, outbound_v2ray, outbound_xhttp, and wireguard templates to enhance JSON output.
- Created a new finalmask.j2 snippet to conditionally include the finalmask based on proxy domain settings and Hiddify Core version._

* Feat: implement custom JSON outbounds for hiddify-core and xray. 
  _- Added support for custom JSON configurations in the Outbounds API, allowing admins to define hiddify-core outbound, endpoint, and xray outbound objects.
- Introduced new outbound modes: 'core_outbound', 'core_endpoint', and 'xray_outbound'.
- Enhanced the OutboundDialog component to handle custom JSON input, including validation and example configurations.
- Updated backend models and API to store and validate custom JSON entries, ensuring they are checked by the respective core before saving.
- Improved UI translations to accommodate new features and provide guidance on custom JSON usage._

* Feat: implement threading for user application process. 
  _- Introduced a new threading mechanism to handle the `quick_apply_users` function, allowing multiple requests to queue while the command is running.
- Added a worker function to manage the application of user changes, ensuring that the latest changes are always applied.
- Implemented logging for error handling during the user application process to improve debugging and monitoring._

* Feat: update backup restore options and UI components. 
  _- Renamed `override_root_admin` to `replace_owner_admin` in the RestoreOptions interface to clarify functionality.
- Updated RestoreCard component to reflect the new option name and adjusted associated UI elements.
- Enhanced translations for both English and Persian to include new terms related to the owner replacement feature.
- Modified backend API to accommodate the updated restore options, ensuring consistent behavior across the application._

* Feat: introduce fake-TLS domain management for Telegram and ShadowTLS. 
  _- Added support for new fake-TLS modes: 'telegram', 'shadowtls', and 'ssfaketls' in the domain management system.
- Implemented logic to ensure only one instance of each fake-TLS domain can exist per node.
- Updated UI components to reflect the new fake-TLS modes and their restrictions.
- Enhanced backend validation to manage fake-TLS domains effectively, ensuring they sync with their respective settings.
- Improved translations to include new terms related to fake-TLS functionality._

* Refactor: streamline SNI handling and domain fronting logic. 
  _- Removed redundant ECH public name extraction from SNI handling in `sni_host_server_extractor` and `DomainIPVar` class.
- Introduced a new helper function `_is_fronting` to encapsulate domain fronting logic, improving code clarity and maintainability.
- Updated references to ECH information to ensure consistent handling across domain processing functions._

* Feat: enhance ECH handling and domain detection. 
  _- Introduced a new function `get_domain_ech_info` to retrieve ECH configuration for Cloudflare-hosted domains.
- Updated existing functions to utilize the new ECH retrieval method, improving accuracy in ECH information handling.
- Enhanced the public name extraction from ECH configurations for better SNI management.
- Modified templates and proxy configurations to support the new ECH structure, ensuring compatibility across components._

* Feat: enhance UI components and styles for better user experience. 
  _- Updated the topbar background to a dynamic gradient for a more vibrant appearance.
- Replaced Select components with Listbox for improved filtering and selection in various popovers.
- Introduced utility functions for color styling of tags based on core and protocol types, enhancing visual organization.
- Added autofocus functionality to input fields in popovers for improved accessibility and user interaction._

* Feat: add 'add_limits' bulk action for user management. 
  _- Introduced a new bulk action to add data limits and days to selected users.
- Updated the API to handle the new 'add_limits' action, allowing for flexible user management.
- Enhanced the UsersView component with a dialog for inputting limits, improving user experience.
- Updated translations to include new terms related to the 'add_limits' functionality._

* Feat: implement tagging system for users. 
  _- Introduced a new tagging feature allowing admins to assign colored tags to users for better organization and identification.
- Added API endpoints for creating, updating, and removing tags, as well as assigning tags to users.
- Implemented UI components for tag selection and management within user forms and views.
- Enhanced user experience by integrating tag filters and displays in user lists and detail views.
- Updated database models to support tag functionality, ensuring data integrity and efficient retrieval._

* Feat: add log clearing functionality in LogViewerDialog. 
  _- Implemented a clear button to remove log entries, with confirmation dialog and success/error toast notifications.
- Enhanced user experience by allowing users to clear logs directly from the Log Viewer interface._

* Feat: enhance outbound management and synchronization. 
  _- Introduced new functions for managing outbounds, including applying changes from the parent panel and syncing outbound configurations.
- Updated the AdminUser and User models to include preferred outbound slugs, allowing for better outbound management.
- Enhanced the API to support outbound operations, ensuring that outbounds are managed centrally by the parent panel.
- Added new methods for exporting and importing outbound configurations, improving synchronization between parent and child panels.
- Updated database migration scripts to accommodate changes in outbound structure and ensure compatibility.
- Improved translations to reflect new outbound management features._

* Feat: add default outbound management for admins. 
  _- Introduced new functionality for setting a default outbound for admin users and their sub-admins.
- Updated API to handle default outbound settings, including retrieval and application of inherited outbounds.
- Added a new component for selecting default outbound options in the admin form.
- Enhanced admin views to display and manage default outbound settings.
- Improved validation and error handling for outbound selections.
- Updated translations to reflect new outbound management features._

* Support any ports for domains. 

* Feat: implement admin alias functionality. 
  _- Added support for admins to sign in using an alias (username) instead of UUID, enhancing user experience and security.
- Introduced strong password requirements for alias usage, ensuring better account protection.
- Updated admin management API to handle alias creation and validation.
- Enhanced admin views to display and manage aliases, including error handling for invalid aliases.
- Implemented frontend components for alias input and validation, improving user feedback and interaction.
- Added translations and UI updates to reflect the new alias feature._

* Feat: add additional configuration management for admins. 
  _- Introduced a new component for managing additional configurations for admins and their users.
- Updated API to support saving and retrieving additional configurations.
- Enhanced admin and user views to display and edit additional configurations.
- Improved validation and error handling for configuration inputs.
- Added translations for new configuration features._

* Add new outbound manager. 

* Feat: update translations. 

* Feat: enhance proxy configuration and editor functionality. 
  _- Updated the default form for custom proxy settings to use context variables for better data handling.
- Improved the Jinja and JSON5 editors by adjusting their minimum height for better usability.
- Introduced a new utility function to dynamically fit the editor's height to its content.
- Enhanced transport TLS support for raw TCP and gRPC in the proxy validation logic.
- Updated translations to include new HTTP terminology and improved language support.
- Added new presets for raw VLESS over REALITY, streamlining the configuration process for users._

* Fixxray. 

* Feat: add quick setup feature for streamlined initial configuration. 
  _- Introduced a new quick setup process to guide users through initial configuration steps.
- Added components for language selection, password setup, domain management, and finalization.
- Implemented API interactions for quick setup state management and domain handling.
- Enhanced user experience with improved error handling and feedback mechanisms throughout the setup process._

* Add copy qr  code  image. 

* Feat: enhance domain mode handling and reality support. 
  _- Updated domain mode options to include selected modes for both upload and download configurations.
- Introduced functions to determine if domain modes are editable based on proxy settings.
- Improved transport TLS support for reality domains, allowing raw HTTP to utilize TLS effectively.
- Enhanced category management in custom proxy presets to include new reality categories without removing admin-set categories.
- Refactored proxy combination logic to support reality domains across various transport types._

* Make random choice of ips. 

* Feat: enhance node removal functionality and improve user feedback. 
  _- Updated the `remove` method in the nodes API to return a boolean indicating whether the node successfully unlinked from its parent.
- Modified the `confirmRemove` function in `NodesView.vue` to provide user feedback based on the unlinking status, displaying appropriate success or warning messages.
- Added a new `UnregisterParentApi` to handle the scenario where a node is removed by its parent, allowing it to switch to standalone mode.
- Improved the handling of domain normalization in the `Domain` model to prevent duplicate entries during sync operations._

* Feat: implement TLS fragment support in proxy templates. 

* Feat: enhance user login handling and database isolation. 
  _- Added logging for failed updates to the last_online timestamp of admin users during login, improving error tracking.
- Implemented a try-except block to handle potential database update conflicts gracefully.
- Introduced READ COMMITTED isolation level for MySQL/MariaDB to prevent transaction errors during concurrent updates.
- Updated SQLAlchemy engine options to support the new isolation level, ensuring data consistency._

* Feat: implement legacy action dialog for classic system actions. 
  _- Added a new `LegacyAction` interface and `openLegacyAction` function to manage classic system actions in a dialog.
- Introduced `LegacyActionDialog` component to display actions in an iframe, enhancing user experience.
- Updated various components to utilize the new legacy action handling, replacing direct URL navigation with dialog-based interactions.
- Enhanced translations to support new dialog features._

* Feat: enhance admin menu structure and translations. 
  _- Introduced a new `id` property for `AdminMenuGroup` to facilitate menu grouping.
- Defined a constant `GROUP_ORDER` for consistent menu group ordering (manager, settings, help).
- Refactored `useAdminMenu` to dynamically generate menu groups based on server data and frontend routes.
- Updated translations to include new group labels for better localization support._

* Feat: add plugin for adminV2 translations handling. 

* Feat: integrate Monaco editor with loading state and error handling. 
  _- Added a new plugin to handle the prebuilt Monaco editor, improving performance by avoiding bundling.
- Implemented loading state and error messages in the JinjaTextEditor and Json5Editor components.
- Updated translations for loading and error messages.
- Refactored Monaco setup to ensure it loads only when needed, enhancing user experience._

* Optimise build. 

* Refactor: improve backup functionality in CLI. 
  _- Updated the backup task to use os.path.join for better path handling.
- Changed the backup directory creation to set permissions to 750 for enhanced security.
- Modified file opening to use os.open and os.fdopen, ensuring the backup file is only readable by the panel user._

* Remove admin built data. 

* Add  new node page, and integrate old admin with new admin. 

* Rewrite settings page. 

* Feat: add protocols management feature. 

* Feat: implement node management enhancements and new actions view, only super admin can access nodes panel. 
  _- Added a new `_deny_non_super_admin_on_node` function to restrict non-super admins from managing nodes, improving security.
- Introduced the `ActionsView` component to display available system actions for super admins, enhancing user interface and functionality.
- Updated routing to include a dedicated node home page for child panels, providing a clearer navigation experience.
- Enhanced the `CustomProxyEditorView` to support better name management and user feedback for built-in proxies.
- Introduced new global variables for panel mode and node information to streamline data handling across components._

* Refactor: streamline sync operations and enhance parent notification handling. 
  _- Removed deprecated sync fields from the child node's API, focusing on domain synchronization only.
- Introduced a new mechanism to notify the parent of configuration changes in child nodes, improving responsiveness to updates.
- Updated various admin views to utilize the new notification system for user and configuration changes, ensuring consistency across the application.
- Enhanced error handling and logging during synchronization processes to improve debugging and reliability._

* Verify and check multi node configs. 

* Refactor: improve child model timestamp handling and proxy context management. 
  _- Introduced a new `_touch` method in the `Child` model to manage timestamp updates with better concurrency handling.
- Enhanced error logging for database update failures in the `mark_node_to_parent` and `mark_parent_to_node` methods.
- Refactored proxy context handling in `custom_proxy_validate.py` and `jinja_context.py` to streamline data access and improve clarity.
- Removed legacy code related to `HconfigsAccessor` and `RenderContextAdapter` to simplify the context management logic.
- Increased the default timeout in `jinja_download.py` to improve download reliability._

* Feat: enhance error handling in custom proxy operations. 
  _- Introduced a new `apiErrorMessage` function to format server-provided error messages for better user feedback.
- Updated `duplicateBuiltin` and `save` functions in `CustomProxyEditorView.vue` to utilize the new error handling, improving user experience during API calls.
- Enhanced `CustomProxyListView.vue` to handle errors during proxy duplication with user-friendly notifications.
- Added a new utility function to flatten error details for clearer presentation in the UI._

* Refactor: enhance parent registration and error handling in child node management. 
  _- Improved the registration process to ensure the parent unique ID is validated.
- Implemented upsert logic for parent nodes to prevent 500 errors on re-registration.
- Added exception handling during the registration process to log errors and rollback transactions as needed.
- Updated related methods to accept models instead of dictionaries in bulk registration._

* Improve domain proxy selection. 

* Feat: enhance Telegram bot integration with webhook secret validation. 
  _- Always re-register the bot to ensure it uses the current webhook URL/secret.
- Introduced a `webhook_secret` function to derive the secret token from the bot token.
- Updated the TGBotResource to validate the incoming requests against the webhook secret and content type._

* "Block Iranian sites" does nothing. 

* Fix "Resolve IP" switch. 

* Refactor: enhance domain handling by introducing `has_cdn_ip` and updating logic for server domain retention. 
  _- Added `has_cdn_ip` attribute to `DomainIPVar` to track CDN IP presence.
- Updated the `keeps_dst_server` property to include both `has_server_domain` and `has_cdn_ip`.
- Modified related functions to reflect the new logic for domain expansion based on CDN IPs._

* Feat: add support for XHTTP configurations with different upload and download domains. 
  _- Introduced a new configuration option `xhttp_different_up_down_enable` to allow XHTTP setups with distinct upload and download settings._

* Merge pull request #30 from rezasabourinejad/fix/background-commander-args. 
  _fix: pass base_cmd to background commander thread so commands actually run_

* Merge pull request #37 from anupamme/fix-repo-hiddifypanel-multi-agent-cwe-78-hiddifypanel-panel-run-commander-py. 
  _fix: sanitize shell/subprocess call in run_commander.py (CWE-78)_



## v13.0.3 (2026-09-26)

#### Other

* Custom proxy validation is  now optional as  warning not an error. 



## v13.0.2 (2026-09-26)

#### Fix

* Subadmin access. 

#### Other

* Fix sqlalchemy dependency specifier. 



## v13.0.0 (2026-09-26)

#### New

* Lazyload xtlsapi for lower memory usage. 

* Add new comperhensive dashboard. 

* Add last online node, make singbox  and hiddify core working. 

* Add  multiple proxy selector. 

* Multinode. 

* Multi node. 

* Add get configs from child. 

* Add extra params for domains and users that can be used in custom proxy maker. 

* Add dns protocols. 

* Refactor custom proxy. 

#### Fix

* Update validation for inbound ports in proxy configuration. 
  _Modified the validation logic to require at least one inbound TCP or UDP port for modes that require static ports. Updated error messages to reflect this change, ensuring clearer feedback for users regarding port requirements._

* Wiregaurd. 

* Handle IntegrityError during database commit in set_hconfig function. 
  _Added error handling for IntegrityError when committing changes to the database. If an IntegrityError occurs, the session is rolled back, and the function attempts to update the existing configuration value instead of raising an error._

* Pin apscheduler to <4.0.0 to avoid breaking pre-release. 
  _apscheduler 4.0.0a6 removed the apscheduler.schedulers module that
scheduler.py imports, crashing the app on import when a resolver
picked up the pre-release._

* Cli. 

* User package end date calculation for usage reset logic. 

* Naive quic. 

* Restore domain_strategy for older singbox versions. 

* Wiregaurd bug. 

* Encryption=none for non xray cores. 

* Mieru, wiregaurd, xhttp download settings. 

* Update child sync request to use base URL instead of domain. 

* Parent bug. 

* Parent registration. 

* Default tls_layer in the xray server TLS template. 

* Skip inbound ports and domain binding for no_inbound custom proxies. 

* Treat sub_link_only as a domain mode after dropping leftover DomainTypes. 
  _Queries and APIs still filtered the old boolean column and accepted removed modes like old_xtls_direct and auto_cdn_ip._

* Skip cache flush during apply_users so Apply Config does not kill the panel. 
  _Dumping configs was wiping Redis/Jinja caches even when MODE=apply_users, which restarted the same panel process._

* Return a visible error config when client render fails. 
  _Render errors were only printed, so clients still received an empty body with HTTP 200._

* Round TB usage before formatting subscription remarks. 
  _Jinja applied round(3) to 1000 instead of the usage value, so tiny usage showed up as scientific notation._

* Use HTTP/1.1 ALPN and Accept */* for raw HTTP transport. 
  _Full fake headers plus h2 ALPN broke TCP HTTP obfuscation handshakes._

* Label expanded IPv4/IPv6 endpoints in outbound tags. 
  _When a domain is expanded per IP, tags now include the address family so clients can tell the copies apart, and remark fragments are trimmed of the extra newlines._

* Invalidate v3 Jinja and Redis caches when domains or proxies change. 
  _Subscription output could stay stale for 10–20 minutes after Apply Config because proxy_v3 template maps were never dropped._

* Pin CDN TLS to the edge cert and prefer a stable server IP. 
  _CDN clients were pinning the origin cert while the handshake shows the CDN edge cert. Direct/Reality server addresses also pick a stable IPv4-first IP instead of a random cached A/AAAA mix._

* Keep VLESS flow and encryption on xray core only. 
  _hiddify-core VLESS outbounds were getting xray-only flow/encryption and failing to connect; templates now read ctx.hconfig and emit those fields only for xray._

* Emit Reality client configs from L7 proxies instead of pinning termination. 
  _Reality domains no longer auto-bind xray-reality-termination on the client, so /sub and related endpoints get the matching L7 Reality proxies instead of an empty list._

* Wiregaurd and typing issues. 

* Bug. 

* Singbox issues. 

* Bug. 

* Upgrade. 

* Installation bugs, show errors in dump configs, and fix routing bug. 

* Domains. 

* Redis for wiregaurd and telemt. 

* Reality bug. 

* Ssh key generation when a key type is not availble. 

* Tcp mode. 

* Bugs. 

* Xray  api. 

* Issue in extra params. 

#### Other

* Feat: enhance template variables and improve static asset handling. 
  _- Added new template variables for current server time and date arithmetic in `template_variables.py`.
- Replaced the use of `exec` for dynamic path generation with a static variable for panel assets in `jinja_render.py`.
- Updated Nginx template files to utilize the new `panel_static_dir` variable and improved time handling for configuration links._

* Feat: implement danger confirmation for destructive actions. 
  _- Introduced a new `useDangerConfirm` composable to handle confirmation prompts for destructive actions, enhancing user safety during critical operations.
- Updated various components to utilize the new confirmation method, replacing the previous `useConfirm` implementation.
- Enhanced the dashboard and configuration views to ensure consistent confirmation behavior across the application.
- Added localization support for confirmation messages, improving the user experience in different languages._

* Feat: add Vazirmatn font and improve layout responsiveness. 
  _- Integrated the Vazirmatn font for better typography support, especially for RTL languages.
- Enhanced layout styles to ensure better responsiveness across various screen sizes, including adjustments to margins and paddings.
- Updated various components to utilize new CSS properties for improved layout handling.
- Refactored dashboard components for better mobile usability and visual consistency._

* Feat: add POST method support for admin menu actions. 
  _Enhanced the admin menu item functionality by introducing a POST method option for system actions, allowing for confirmation prompts before executing actions. Updated the backend to support this feature and modified the translations to reflect changes in backup file paths._

* Strip spaces  in the parent panel. 

* Refactor backup and restore. 

* Refactor: update backup directory handling and improve file naming. 

* Feat: enhance child fetching and add SyncTlsStoreApi endpoint. 
  _Updated the child fetching function to include a parent API key for improved security and error handling. Increased the node timeout from 3.0 to 30.0 seconds for better performance. Added a new SyncTlsStoreApi endpoint to facilitate the import of TLS certificates into the store, with support for domain-specific syncing. Updated API decorators to enforce role-based access control for enhanced security._

* Feat: implement debug node functionality and enhance dashboard metrics. 
  _Added support for simulating multi-node panels with debug nodes, including a new `debug_node` parameter in API requests. Updated dashboard components to display panel URLs for nodes and improved chart rendering for stacked areas. Enhanced usage statistics to account for debug nodes, ensuring accurate reporting in the dashboard. Additionally, updated translations for clarity on upload and download metrics._

* Refactor: simplify version formatting in PlatformVar. 

* Feat: add domain creation template and update domain validation. 
  _Introduced a new template for domain creation and updated the domain field validation to include a filter for whitespace. The changes enhance the user interface and improve input handling for domain entries._

* Chore: update deploy path references for services/panel rename. 
  _The panel's deployment directory is being renamed from
services/hiddify-panel to services/panel; update hardcoded paths in
source, translation catalogs, and the compiled admin UI bundle to
match._

* Chore: update MANIFEST.in to prune admin_v2 directory, preventing inclusion of node_modules in the sdist and wheel. 

* Chore: update package inclusion in pyproject.toml to include all subpackages and refine exclusion patterns; enhance GitHub Actions workflow for building and publishing with improved error handling and dependency management. 

* Refactor: update DashboardView styles and JavaScript components for improved layout and functionality; enhance progress bar and toggle button implementations. 

* Feat: update UsersTrendCard component with new online user metrics and improved layout; add missing translations for online statistics. 

* Refactor: update dashboard components with improved tooltip functionality, enhance data handling for user and usage metrics, and streamline node health display. 

* Update apscheduler. 

* Optimize memory usage: replace Celery with APScheduler for background tasks, streamline app initialization, and update dependencies. 

* Feat: add DumpServerConfigs API and improve admin routing for first setup. 

* Feat: enhance dashboard components with node health metrics, improved charting, and new UI elements for better data visualization. 

* Speed up initial configs. 

* Feat: improve AdminUser and User management with enhanced UUID handling, parent admin resolution, and usage statistics validation. 

* Feat: enhance bulk registration and child ID resolution for various models, including ServerIp, TlsStore, and Proxy. 

* Feat: implement admin role validation and permission checks for creating and updating AdminUser. 

* Feat: enhance client config rendering to handle domains related to child. 

* Feat: implement legacy ENUM value remapping and enhance AdminUser timestamp updates. 

* Feat: implement last_online and last_modified_time tracking for AdminUser. 

* Feat: enhance TLS certificate handling with subject alternative names and hostname validation. 

* Fix node auth bug. 

* Feat: add DNS resolver configuration and decoy upstream snippets for HAProxy templates. 

* Temporaty fix for wiregaurd port. 

* Improve: admin list UX, override revert, and template placeholder validation. 

* Improve domain detection. 

* Fix removed column. 

* Add 3 minutes negative cache for errory config fetch. 

* Add all important domain fields. 

* Add xray array config generation, centeralized tag name. 

* Chore: tidy unused imports in database.py. 

* Make db models type safe. 

* Disable xhttp for singbox, fix domain for proxies. 

* Update api models from marshalow to pydantic. 

* Add new validation information, fix singbox configs, improve stablity. 

* Test and improve proxy supports for 80 protocols. 

* Make all protocols working fix  bugs. 

* Revert http proxy. 

* Add vless encryption, flow, insecure, http tcp none reality tcp, and much more. 

* Improve protocol compatibility. 

* Update. 

* Fix upgrade. 

* Fix upgrade issue. 

* Fix issues. 

* Update. 

* Update translation. 

* Update. 

* Update. 

* New version. 

* WIP. Add new dashboard and fully configurable backend. 

* Update. 

* Update. 

* Update. 



## v12.3.1 (2026-05-26)

#### Fix

* Issue. 



## v12.3.0 (2026-04-28)

#### New

* Add support for any domain type. 

* Add additional configs. 

* Add public ports for relay servers. 

* Add 7 days action to users, disable ip resolving in domain page, make domain page better. 

* Add dnstt. 

#### Fix

* Bug. 

* Zombie process. 

* Bug. 

* Issue. 

* Merge. 

* Issue. 

#### Other

* Merge pull request #26 from MikeKoroban/fix-wg-address. 
  _Fix missing WireGuard local interface address in sing-box subscription JSON for Hiddify clients._

* Fix WireGuard share-link generation for Hiddify app. 

* Add more dummy domains. 

* Add vaydns. 

* Update. 

* Update. 

* Update. 

* Update translations. 

* Update translations. 

* Disable ech for naive. 

* Merge branch 'main' of github.com:hiddify/Hiddify-Panel. 

* Update translations. 

* Update translations. 

* Merge branch 'dev' of github.com:hiddify/Hiddify-Panel into dev. 

* Update README.md. 

* Update installation link in README.md. 

* Update README.md. 

* Merge branch 'dev' of github.com:hiddify/Hiddify-Panel into dev. 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Update translations. 



## v12.0.0 (2026-02-21)

#### New

* Add accountable MTPRoxy. 

* Sperate mieru udp/tcp and customizable mieru , better naive quic support. 

* Add mieru and naive. 

#### Fix

* Password. 

* Wiregaurd and naive,ssh, mieru user usage. 

* Ech. 

* Mieru tcp. 

* H2. 

* Translation. 

* Ssh proxy. 

#### Other

* Update translations. 

* Update translations. 

* Update translations. 

* Update translations. 

* Update translations. 

* Update translations. 

* Update dependenceis, fix cloudflare api, xray json , issue in user uuid. 

* Update translations. 

* Update translations. 

* Update translations. 

* Update translations. 

* Merge pull request #21 from Alighaemi9731/feature/ech-support. 
  _feat(ech): add TLS ECH support in generated links_

* Update init_db.py. 

* Update QuickSetup.py. 

* Refactor SwitchField assignment for clarity. 

* Merge branch 'dev' into feature/ech-support. 

* Merge pull request #20 from Alighaemi9731/fix/max-active-users-zero. 
  _fix(admin): correct max active users count in admin list_

* Merge pull request #23 from Alighaemi9731/tls-fragment-packets-config-latest. 
  _feat(tls-trick): make fragment packets configurable (latest base)_

* Feat(tls-trick): make fragment packets configurable. 

* Merge branch 'dev' of github.com:hiddify/Hiddify-Panel into dev. 

* Update translations. 

* Fix(init_db): backfill ECH settings when db is already latest. 

* Fix(migration): always ensure ECH configs exist on upgraded installs. 

* Fix(ui): clean ECH setting labels in admin forms. 

* Feat(ech): add TLS ECH setting and inject ech into generated links. 

* Fix(admin): correct max active users count in admin list. 



## v11.0.17 (2026-01-25)

#### Other

* Merge branch 'tmp' into dev. 

* Update translations. 



## v11.0.16 (2026-01-25)

#### Other

* Update translations. 



## v11.0.15 (2026-01-25)

#### Other

* Update translations. 



## v11.0.14 (2026-01-24)

#### New

* Add 7 days action to users, disable ip resolving in domain page, make domain page better. 

* Add h2 support, add IP certificate, 

#### Other

* Update translation. 

* Update packages. 

* Delete 1pyproject.toml. 

* Delete a.txt. 

* Update translations. 

* Update translations. 



## v11.0.13 (2025-09-12)

#### Other

* Update translations. 



## v11.0.12 (2025-09-12)

#### New

* Add resolve IP option to domain. 

#### Fix

* * in domain name. 

#### Other

* Fix ooni issue. 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Update translations. 

* Update translations. 



## v11.0.11 (2025-07-12)

#### New

* Add actions to users. 

#### Other

* Update translations. 



## v11.0.10 (2025-07-12)

#### Other

* Disable alpn for http. 

* Add no headers in tcp stream and fix tcp settings in xray full. 

* Merge branch 'dev' of github.com:hiddify/Hiddify-Panel into dev. 

* Update translations. 



## v11.0.8 (2025-07-11)

#### Other

* Update translations. 



## v11.0.7 (2025-07-11)

#### Other

* Update translations. 



## v11.0.6 (2025-07-11)

#### Other

* Update translations. 



## v11.0.5 (2025-07-11)

#### Other

* Update translations. 



## v11.0.4 (2025-07-11)

#### Other

* Merge branch 'main' into dev. 

* Merge branch 'main' of github.com:hiddify/Hiddify-Panel. 

* Update translations. 

* Update translations. 

* Update translations. 

* Use dev branch for build translation. 

* Update release script. 



## v11.0.3 (2025-07-11)

#### New

* Add singbox support again, improve xray usage. 



## v11.0.1 (2025-07-10)

#### Other

* Merge branch 'main' into dev. 

* Merge pull request #19 from hiddify/beta. 
  _release_

* Update translations. 

* Merge pull request #18 from hiddify/beta. 
  _10.86.2_

* Enable tcp reality by default. 



## v11.0.0 (2025-07-10)

#### Fix

* Ssh bug. 

#### Other

* Prevent duplicate ports. 



## v10.86.3 (2025-07-10)

#### Other

* Merge branch 'dev' of github.com:hiddify/Hiddify-Panel into dev. 

* Chore: update translations with Fink 🐦 



## v10.86.2 (2025-07-10)

#### Other

* Add xray strinde ssh support. 



## v10.86.1 (2025-07-10)

#### New

* Add splithttp for old xray clients. 

#### Fix

* Change proxy settings. 

* Bug. 

* Typo. 

* Test bug. 

* Installation issues. 

* Db issue. 

* Child. 

* Db not init issue. 

* Release bug. 

* Exception showing. 

* Std out issue generation. 

* Bug. 

* Bug. 

* Webapp installation. 

* Refactor to xhttp. 

* Refactor splithttp to xhttp. 

* Upgrade issue. 

* My translation. 

#### Other

* Add resolve ip and fix cdn ip. 

* Update useragegnt. 

* Add support for reality grpc, tcp and xhttp. 

* Add translation and fix port bug. 

* Add all params to sub url. 

* New xhttp, now it is possible to have two distinct domain or alpn for download and upload, add parameters to proxies. 

* Improve auto ip selector, add random latest user_agent. 

* Disable singbox routing. 

* Update to singbox 1.11. 

* Update singbox configs. 

* Add host to tcp settings. 

* Use same date time in update. 

* Fix fragment order. 

* Speed up usage and fix concurrent bug. 

* Add reality xhttp and fix the view avaible proxies page. 

* Use global index. 

* Remove inetfaces. 

* Merge branch 'dev' into beta. 

* Update marshmallow. 

* Merge pull request #15 from tesilaaliset/fix/pin_marshmellow_version. 
  _Pining marshmellow version on uv_

* Pining marshmellow version on uv. 

* Update release script. 

* Update release script. 

* Merge pull request #12 from tesilaaliset/fix/fix_session_config_background_job. 
  _Fix using session for hiddify panel after removing flask from backgro…_

* Fix using session for hiddify panel after removing flask from background jobs. 

* Remove unused import. 

* Updte. 

* Add DISABLE_AUTO_UPDATE. 

* Improve ram and cpu usage. 

* Better logging for exceptions. 

* Convert package manager to uv. 

* Disallow background task until db upgrade is done. 

* Remove useless sqlachemy serializer. 

* Make less memory usage for background task and excluding flask in background task. 

* Reduce 70% memory usage due to inactive for most users the cloudflare api and some other enhancements. 

* Merge branch 'main' of github.com:hiddify/Hiddify-Panel. 

* Update translations. 

* Update translations. 

* Merge pull request #4 from ninjastrikers/main. 
  _chore: update translations with Fink 🐦_

* Merge branch 'hiddify:main' into main. 

* Update config_enum.py. 
  _adding my_

* Chore: update translations with Fink 🐦 

* Merge branch 'main' of github.com:hiddify/Hiddify-Panel. 

* Update translations. 

* Update translations. 

* Merge branch 'main' of github.com:hiddify/Hiddify-Panel. 

* Merge pull request #10 from tesilaaliset/main. 
  _Fix error on transport key_

* Fix error on transport key. 

* Merge pull request #9 from tesilaaliset/fix/fix_poetry. 
  _Update poetry version_

* Update. 

* Merge pull request #6 from legiz-ru/mihomo. 
  _enhancements for xray, sing-box, clash configs_

* Enhancements for xray, sing-box, clash configs. 
  _clash config:
replace zh to cn for correct create config
add geoip&geosite rule-sets for ir,cn,ru with DIRECT route
GEOIP,IR & DOMAIN-SUFFIX,.ir replace to rule-sets

sing-box:
replace zh to cn for correct create config
replace .srs links to .srs from hiddify-geo
fix rule-set sing-box 1.8+ for .cn

xray config:
add geoip:ru & geosite:category-ru for DIRECT_

* Merge pull request #5 from legiz-ru/mihomo. 
  _add mihomo and fix sb_

* Add mihomo and fix sb. 
  _fix subname for sing-box app
add clash meta for android
add clash verge rev_

* Add clash icons. 
  _add clash meta for android
add clash verge rev_

* Update translations. 

* Merge branch 'main' of github.com:hiddify/Hiddify-Panel. 

* Update translations. 

* Update user page. 

* Merge branch 'main' of github.com:hiddify/Hiddify-Panel. 

* Update translations. 



## v10.80.10 (2024-12-18)

#### Other

* Update translations. 



## v10.80.9 (2024-12-18)

#### Fix

* Bug. 

#### Other

* Update translations. 



## v10.80.8 (2024-12-17)

#### New

* Optimize cli. 

#### Fix

* Upgrade for xhttp. 

#### Other

* Merge pull request #3 from ninjastrikers/main. 
  _Add Burmese to QuickSetup and Update Burmese translations_

* Added lang.my in SettingAdmin.py. 

* Adding lang.my in QuickSetup. 

* Merge branch 'hiddify:main' into main. 

* Update Burmese translation. 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Update translations. 



## v10.80.7 (2024-12-15)

#### Other

* Update translations. 



## v10.80.6 (2024-12-15)

#### Other

* Merge branch 'main' of github.com:hiddify/Hiddify-Panel. 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Update translations. 



## v10.80.4 (2024-12-15)

#### Fix

* Telegram backup bug. 

#### Other

* Make utf8 backup. 



## v10.80.3 (2024-12-15)

#### Other

* Update app list and remove hiddifyn hiddifyng and hiddifyclash. 

* Update to singbox 1.10 template. 



## v10.80.0 (2024-12-15)

#### New

* Add wireguard and shadowsocks to supported protocols for v2rayng. 

* Add all wiregaurds to wireguard configs. 

* Add grpc. 

* Disable auto password generation. 

* Add max ip api. 

* Allow reset usage after reset days. 

* Update translations. 

* Fetch xray configs if use xray backend in hiddify next is enabled. 

* Make dotenv loads from app.cfg. 

* Add password auth in REDIS_URI. 

* Add local host keys in sub link. 

* Set ssh host keys from configs to be able to make backup. 

* Add password for admins. 

#### Changes

* Update dependencies. 

#### Fix

* Version. 

* Resolve bug. 

* Translation issue. 

* Bug when a key is not needed. 

* Fake domain bug. 

* Typo. 

* Excpetion. 

* Translations. 

* Domain bugs. 

* Bug. 

* Ipv6 in quick setup. 

* Ipv6 check in quick setup. 

* Cloudflare bug. 

* Bug. 

* Backup to telegram issue. 

* Exception view in api. 

* Csrf issue in proxy. 

* Missed package. 

* Mysqlclient. 

* Cache iisue. 

#### Other

* Merge branch 'main' of github.com:hiddify/Hiddify-Panel. 

* Update translations. 

* Update translations. 

* Update. 

* Update translations. 

* Merge branch 'main' of github.com:hiddify/Hiddify-Panel. 

* Merge pull request #1 from legiz-ru/ru_extended. 
  _Add Russia to QuickSetup_

* Add Russia to QuickSetup. 

* Better presentation of wireguard configs. 

* Never remove json translation. 

* Rename splithttp to xhttp. 

* Better manage users. 

* Improve. 

* Update domain handler. 

* Refactor domain checker. 

* Improve some codes. 

* Improve tg bot exception handling. 

* Optimize active users. 

* Remove. 

* Remove bug. 

* Refactor the code and add modules dynamicatonally for future extensions. 

* Create app. 

* Update translations. 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Update translations. 

* Update translations. 

* Merge branch 'main' of github.com:hiddify/Hiddify-Panel. 

* Update translations. 

* Check. 

* Merge branch 'main' of github.com:hiddify/Hiddify-Panel. 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Update translations. 

* Update. 

* Update translations. 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Update dependencies. 

* Update cloudflare api. 

* Update. 

* Remove unused packages. 

* Update translations. 

* Add reset owner password cli. 

* Enabling CSRF for Panel. 

* Switching to poetry. 

* Save ssh host keys in the databse. 

* Merge pull request #224 from legiz-ru/updateapplinks. 
  _add hiddify ios client(Update apps_api.py)_

* Add hiddify ios client(Update apps_api.py) 

* Merge pull request #223 from legiz-ru/updateapplinks. 
  _Add sing-box graphic client + fix v2rayng github url (Update apps_api_.py)_

* Fix MacOS singbox DMG download apps_api.py. 

* Change sorting app list apps_api.py. 

* Fix direct macos dmg sing-box apps_api.py. 

* Fix direct github download sing-box android apps_api.py. 

* Fix direct android apk sing-box apps_api.py. 

* Fix v2rayng and sing-box android direct link. 
  _Update apps_api.py_

* Apps_api.py correct apps_data += 

* Merge pull request #1 from legiz-ru/updateapplinks2. 
  _add sing-box apps_api_

* Add sing-box apps_api. 

* Add sing-box (en lang) 

* Add sing-box (pt lang) 

* Add sing-box (fa lang) 

* Add sing-box (ru lang) 

* Add sing-box. 

* Add sing-box. 

* Add singbox ico. 

* Merge pull request #221 from ninjastrikers/main. 
  _Adding Burmese (my) translations_

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Merge pull request #222 from legiz-ru/main. 
  _Fix for RU sing-box config [Update base_singbox_config.json.j2]_

* Update base_singbox_config.json.j2. 
  _fixing sing-box json for bypass geosite-ru geoip-ru https://github.com/hiddify/Hiddify-Manager/issues/4545_

* Update translations. 



## v10.70.7 (2024-08-19)

#### Other

* Merge branch 'main' of github.com:hiddify/Hiddify-Panel. 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Update translations. 



## v10.70.6 (2024-08-17)

#### Fix

* Telegram bot backup. 



## v10.70.5 (2024-08-15)

#### Fix

* Telegram exception. 

#### Other

* Make null configs no ping. 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Update translations. 



## v10.70.4 (2024-08-02)

#### Fix

* Bug. 

#### Other

* Update translations. 



## v10.70.3 (2024-08-02)

#### Fix

* Daily usage. 

* Qrcode not fit to modal. 

#### Other

* Merge branch 'main' of github.com:hiddify/Hiddify-Panel. 

* Chore: update translations with Fink 🐦 

* Merge pull request #219 from XopoIII/main. 
  _Update translations_

* Merge branch 'main' into main. 

* Merge pull request #220 from jxo-me/main. 
  _Update qrcode.js Fix QR code style overflow_

* Merge branch 'hiddify:main' into main. 

* Update qrcode.js Fix QR code style overflow. 
  _Fix QR code style overflow_

* Merge branch 'main' into main. 

* Chore: update translations with Fink 🐦 

* Update translations. 



## v10.70.2 (2024-07-30)

#### Fix

* Buggy update. 

#### Other

* Merge branch 'main' of github.com:hiddify/Hiddify-Panel. 

* Update translations. 



## v10.70.1 (2024-07-30)

#### Other

* Add more logs to usage update. 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Add generate_204. 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Update translations. 



## v10.70.0 (2024-07-29)

#### New

* Add  url test. 

* Add xray fragment. 

* Add h3 for splithttp. 

* Add html editor for user custom text. 

* Add wiregaurd output for wireguard application. 

* Add splithttp. 

* Add lock in updating usage. 

* Add try catch in get user usage. 

#### Changes

* Add alpn to path. 

* Work splithttp in hiddify. 

#### Fix

* Clash link. 

* Shadowtls. 

* Shadowsocks bug. 

* Quic bug in sub link. 

* Xray bug. 

* Quic. 

* Bug???? 

* Api patch bug. 

* Bot issue. 

* Permission issue. 

* Incorrect ssh warning. 

* Reality issue. 

* Bug. 

* Incorrect  usage. 

* Bug in adding fake domain. 

#### Other

* Wireguard tuic and hysteria added to clashmeta link. 

* Update translations. 

* Remove wireguard noise. 

* Update translations. 

* Update translations. 

* Remove fragment in for quic. 

* Update translations. 

* Update translations. 

* Update translations. 

* Update translations. 

* Chore: update translations with Fink 🐦 

* Update translations. 

* Change useragent of splithttp. 

* Add more tags for free text. 

* Update translations. 

* Chore: update translations with Fink 🐦 

* Update translations. 

* Update translations. 

* Better reinstall or apply policy. 

* Merge branch 'main' of github.com:hiddify/Hiddify-Panel. 

* Update translations. 

* Reduce overhead. 

* Reduce overhead. 

* Force:60 seconds lock. 

* Disable splithttp by default. 

* Merge branch 'main' of github.com:hiddify/Hiddify-Panel. 

* Update translations. 



## v10.50.4 (2024-07-17)

#### Fix

* Small bugs. 

#### Other

* Merge branch 'main' of github.com:hiddify/Hiddify-Panel. 

* Update translations. 



## v10.50.3 (2024-07-14)

#### Other

* Update translations. 



## v10.50.2 (2024-07-14)

#### Fix

* Reality bug. 

* Ignoring fake domain for no domain proxies. 

#### Other

* Update translations. 



## v10.50.1 (2024-07-14)

#### Other

* Update translations. 



## v10.50.0 (2024-07-14)

#### New

* Better ipv6 and ipv4 managemnt. 

* Add quick setup steps and disable some services by default. 

* Add more system api such as update usage and all configs. 

#### Changes

* Update api to v3. 

* Better ui for start and end date. 

#### Fix

* Xray in json config. 

* Reset cache bug. 

* Invalidate cache after changing settings. 

* Sorting issue. 

* Api uuid bug. 

* Translation bug. 

* Bug in v2ray. 

* Bugs in update usage. 

* Sorting bug. 

* Xray sub order. 

#### Other

* Update translations. 

* Update translations. 

* Allow fake domain to be empty. 

* Merge branch 'main' of github.com:hiddify/Hiddify-Panel. 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Allow host to be empty. 

* Update translations. 

* Merge branch 'main' of github.com:hiddify/Hiddify-Panel. 

* Update translations. 

* Update. 

* Update translations. 

* Update_translation. 

* Merge branch 'main' of github.com:hiddify/Hiddify-Panel. 

* Update translations. 

* Add id in user. 

* Update translations. 

* Temporary remove active devices. 

* Optimize update xray  usage. 

* Optimize update wireguard  usage. 

* Optimize update ssh usage. 

* Update translations. 

* Chore: update translations with Fink 🐦 

* Update translations. 

* Fix bug. 

* Update translations. 



## v10.30.6 (2024-07-06)

#### Changes

* Default  of reset usage and reset days are not false. 

#### Other

* Update translations. 



## v10.30.4 (2024-07-02)

#### Other

* Update translations. 



## v10.30.2 (2024-07-02)

#### Other

* Merge branch 'main' of github.com:hiddify/Hiddify-Panel. 

* Update translations. 



## v10.30.0 (2024-07-02)

#### New

* Add reset proxies. 

* Optimize priodic reset usage. 

#### Changes

* Better logging. 

* Fix red lines for hconfig. 

* Fix & refactor cloudflare api codes. 

* Reduce complexity for reality domain validation. 

* Fix possible bug. 

* Improve sync child with parent operation. 

* Refactor logger. 

* Sync node in background. 

* Refactor version checking. 

* Vmess "security" field to auto instead of chacha20-poly1305. 

* Enable hysteria2 on old_xtls_direct domain. 

* Refactor Domain model. 

* Hide sub enable/disable toggle(except xray json) 

* Send configs even if the sub is disabled. 

* Refactor. 

#### Fix

* Bug. 

* Lang change in admin. 

* Custom type. 

* Resetting user's usage value in update usage operation. 

* Typo. 

* The shadowsocks2022 config in V2rayng, Streisand, Shadowrocket (the link sub) the other shadowsocks related configs like shadowtls, ssfaketls should be fixed. 

* The shadowsocks2022 config in V2rayng (xray sub) 

* Last_version not defined. 

* Enabling/disabling ssfaketls. 

* Cloudflare api bug related to root/sub domains. 

* ASN checking. 

* Default warp mode. 

* Not installing warp. 

* Child's user/admin links bug. 

* Parent panel links bug. 

* Bug. 

* Outside app context bug. 

* Wireguard usage api bug. 

* Bugs related to venv. 

* Venv bug. 

* Bug & refactor. 

* Telegram bot registering bug. 

* Incorrect condition when current_usage_GB is 0 bug. 

* User api endpoints. 

* Admin api endpoints. 

* Hiddifycli_enable key not found bug. 

* Send xray sub if client supports. 

* Mux in xray sub. 

* Sub bug. 

#### Other

* Update. 

* Update translations. 

* Remove enable keyword in translations. 

* Update translations. 

* Merge branch 'main' of github.com:hiddify/Hiddify-Panel. 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Explicitly remove expiry date. 

* Fix. 

* Merge pull request #214 from Iam54r1n4/devp10-patch-21. 
  _Fix resetting user's usage value in update usage_

* Update usage.py. 

* Update user.py. 

* Merge pull request #216 from Iam54r1n4/devp10-patch-23. 
  _Fix the shadowsocks2022 bug in V2rayng, Streisand, Shadowrocket clients_

* Update xray.py. 

* Merge pull request #213 from Iam54r1n4/devp10-patch-20. 
  _Fix cloudflare API section_

* Merge pull request #212 from Iam54r1n4/devp10-patch-19. 
  _Fix adding reality domain_

* Merge pull request #217 from glory7sa/main. 
  _Update translations RU_

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Merge pull request #215 from Iam54r1n4/devp10-patch-22. 
  _Fix warp installation & Disable telegram mtproto by default_

* Merge pull request #211 from Iam54r1n4/devp10-patch-18. 
  _Improve api security_

* Improve: api security fixed admin privilege esclation. 

* Merge pull request #210 from Iam54r1n4/devp10-patch-17. 
  _Improve security_

* Improve: security Thanks to N1k4, an XSS vulnerability was detected, this commit fixes it Note: the bleach library is deprecated but i think it's still the best choice. 

* Merge pull request #209 from Iam54r1n4/devp10-patch-15. 
  _Run sync child with parent operation in seperate thread & Improve sync api_

* Del: initiate logger log. 

* Merge pull request #208 from Iam54r1n4/devp10-patch-16. 
  _Fix version checking_

* Add: todo. 

* Merge pull request #206 from Iam54r1n4/backward-hysteria-tuic_old_direct_domain. 
  _Update domain.py_

* Update domain.py. 

* Merge pull request #207 from Iam54r1n4/devp10-patch-14. 
  _Fix wireguard usage api bug_

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Chore: update translations with Fink 🐦 

* Update translations. 

* Merge branch 'main' of github.com:hiddify/Hiddify-Panel. 

* Merge pull request #201 from Iam54r1n4/devp10-patch-10. 
  _Fix venv bug panel side_

* Merge pull request #202 from Iam54r1n4/devp10-patch-11. 
  _Change vmess "security" field to auto instead of chacha20-poly1305_

* Merge pull request #203 from Iam54r1n4/devp10-patch-12. 
  _Change enable hysteria2 on old_xtls_direct domain_

* Merge pull request #204 from Iam54r1n4/patch-1. 
  _Update user.py (API bug)_

* Update user.py. 

* Merge pull request #205 from Iam54r1n4/devp10-patch-13. 
  _Refactor Domain model_

* Merge pull request #199 from Iam54r1n4/devp10-patch-8. 
  _Change sending sub_

* Merge pull request #198 from Iam54r1n4/fix-usages-color. 
  _Fix usages color_

* Better darkmode view. 

* Fix usages color. 

* Merge pull request #200 from Iam54r1n4/devp10-patch-9. 
  _Fix api bug_

* Add: fetching telegram bot info command to hiddifypanel cli. 

* Merge pull request #197 from Iam54r1n4/devp10-patch-7. 
  _Fix & Refactor APIs_

* Merge pull request #196 from Iam54r1n4/devp10-patch-6. 
  _Add enable/disable(ing) specific subscriptions feature_

* Add: enable/disable(ing) specific subscriptions. 

* Fink 🐦: update translations. 

* Fink 🐦: update translations. 

* Fink 🐦: update translations. 

* Fink 🐦: update translations. 

* Fink 🐦: update translations. 

* Fink 🐦: update translations. 

* Fink 🐦: update translations. 

* Fink 🐦: update translations. 

* Fink 🐦: update translations. 

* Fink 🐦: update translations. 

* Fink 🐦: update translations. 

* Fink 🐦: update translations. 

* Fink 🐦: update translations. 

* Fink 🐦: update translations. 



## v10.20.3 (2024-04-12)

#### Fix

* Another warp_sites bug. 

#### Other

* Merge pull request #195 from Iam54r1n4/devp10-patch-5. 
  _Add usage to xray sub & code refactor_

* Add: usage to xray sub & code refactor. 

* Merge pull request #194 from Iam54r1n4/devp10-patch-4. 
  _Fix another warp_sites bug_

* Update translations. 



## v10.20.2 (2024-04-12)

#### Fix

* Warp_sites validation. 

#### Other

* Merge pull request #193 from Iam54r1n4/devp10-patch-4. 
  _Fix warp_sites validation_



## v10.20.1 (2024-04-12)

#### Other

* Update translations. 

* Update. 



## v10.20.0 (2024-04-12)

#### New

* Add warp_sites validator. 

* Add remaining days to reset. 

#### Changes

* Auth. 

* Remove uuid as apikey (except for register) 

* Better redis cache invalidation. 

* Seperate child and node. 

* Don't login with super admin account in node api calls need to be tested. 

* Use Child.current instead of g.node in node apis need to be tested. 

* Log to stdout. 

* Refactor api_client(test) 

* Refactor. 

* User model ips property to devices. 

* Improve code. 

* Refactor api structure & implement get_panel_info function. 

* Better query. 

* Refactor child.py. 

* Node auth. 

* Child-parent(node) auth. 

* Parse parent_panel as it's parent url with uuid (no unique id) 

* Refactor. 

* Refactor & bug fix. 

* Hide parent settings for now. 

* Refactor. 

* Hide parent setting when panel is in parent mode. 

* Refactor. 

* Refactor. 

* Refactor & bug fix. 

* Authentication approach in api calls between child and parent. 

* Little refactor. 

* Improve usage api approach. 

* Enable sync with parent when needed. 

* Refactor child aliveness api. 

* Send parent api request with api key. 

* Parent APIs route (remove UUID) 

* Refactor. 

* Cleanup. 

* Refactor & bug fix - child-parent-api. 

* Don't set child_unique_id field manually in apis(there's no need anhymore) little refactoring. 

* Change panel self child(child with 0 id) unique_id to hconfig(ConfigEnum.unique_id) instead of default "self" value. 

* ConfigEnum.parent_panel category to too_advanced. 

#### Fix

* Get only enabled proxies for subs. 

* Show tuic enable & port options in sttings. 

* Show hysteria enable option. 

* Flash bug when enable/disable ing proxies. 

* Don't send unsupported protocols in v2rayng sub. 

* Typo. 

* Shadowsocks config & update usage bug. 

* Xray update usage bugs. 

* Icon. 

* Markup session bug, disallow duplicate domain. 

* Bug in adding new enum. 

* Proxy status byg. 

* Bug. 

* Child bug. 

* Sqlachemey update. 

* Send backup to admin through telegram bot. 

* Add admin bug. 

* Issue. 

* Empty sites. 

* Get proxies. 

* Bug. 

* Bug. 

* Bug. 

* Node auth. 

* Redis_cache again. 

* Redis_cache bug. 

* Usage. 

* Bug. 

* Bug. 

* Bug. 

* Bug in usage api. 

* Bug. 

* Bugs. 

* Circular import. 

* Bug. 

* Missing import. 

* Missing import. 

* Status api bug. 

* Bug. 

* Circular dependency. 

* Refator. 

* Merge conflict. 

* Bug. 

* Users usage api bug. 

* Sync request bug. 

* Bug in register api. 

* Adding parent. 

* Status api bug. 

* Flask error handler. 

* Bug. 

* Bug in hiddify_api & init child APIs to app. 

* Bug in hiddify_api. 

* Bug in authentication. 

* Small bug. 

* Register/sync. 

* Parent admin links in admin layout sidebar. 

* Sync usage with parent automatically. 

* Usage api (child side) 

* Usage api (in child) 

* Usage api. 

* Child parent usage api. 

* Bug. 

* Usage api (test) 

* Bug in getting child status. 

* Parent dashboard bug. 

* Adding domain bug. 

* Admin layout ui (parent mode) 

* Bugs. 

* Bug. 

* Bug. 

* Bug and add description. 

#### Other

* Merge pull request #192 from Iam54r1n4/devp10-patch-3. 
  _Handle v2rayng sub & bug fix_

* Add: add xray json configs to auto sub options. 

* Refactor. 

* Fix bug? 

* Update. 

* Update translations. 

* Revert SerializerMixin. 

* Merge pull request #191 from Iam54r1n4/devp10-patch-2. 
  _Fix shadowsocks bug_

* Add: xray subscription to UI. 

* Fink 🐦: update translations. 

* Fink 🐦: update translations. 

* Fink 🐦: update translations. 

* Fink 🐦: update translations. 

* Fink 🐦: update translations. 

* Fink 🐦: update translations. 

* Fink 🐦: update translations. 

* Fink 🐦: update translations. 

* Fink 🐦: update translations. 

* Fink 🐦: update translations. 

* Fink 🐦: update translations. 

* Fink 🐦: update translations. 

* Fink 🐦: update translations. 

* Fink 🐦: update translations. 

* Fink 🐦: update translations. 

* Fink 🐦: update translations. 

* Fink 🐦: update translations. 

* Update translations. 

* Update translations. 

* Merge branch 'main' of github.com:hiddify/Hiddify-Panel. 

* Update translations. 

* Fix bug of init db printing not stderr. 

* Update translations. 

* Update. 

* Merge pull request #189 from Iscgr/main. 
  _Update translations_

* Fink 🐦: update translations. 

* Fink 🐦: update translations. 

* Fink 🐦: update translations. 

* Fink 🐦: update translations. 

* Fink 🐦: update translations. 

* Fink 🐦: update translations. 

* Fink 🐦: update translations. 

* Merge branch 'hiddify:main' into main. 

* Fink 🐦: update translations. 

* Merge pull request #190 from Iam54r1n4/devp10-patch-1. 
  _Bug fix_

* Update. 

* Fink 🐦: update translations. 

* Update. 

* Update to python 3.13. 

* Update. 

* Update. 

* Update dependencies. 

* Update translations. 

* Merge. 

* Merge pull request #187 from Iam54r1n4/devp-child-parent. 
  _Implement child-parent(Nodes) API (Partly)_

* Update config.py. 

* Update child.py. 

* Update api_client.py. 

* Update api_client.py. 

* Update base.py. 

* Merge branch 'main' into devp-child-parent. 

* Merge pull request #188 from Iam54r1n4/devp-disable-config. 
  _disable unwanted configs_

* Add: quic/xtls/h2"_enable" configs. 

* Add: tcp enable. 

* Add: vless/trojan/reality"_enable" configs. 

* Merge pull request #183 from NiklasBuchfink/main. 
  _Add Ninja i18n lint action_

* Rename ninja-i18n.yml to ninja_i18n.yml. 

* Add ninja-i18n.yml. 

* Chg. 

* Del: parent_admin_uuid config. 

* Chg. 

* Add: string/bool field to hconfig schema. 

* Chg. 

* Add: enum type descr to config_enum.py. 

* Add: logging to child/parent apis. 

* Add: invalidate cache after sync/register. 

* Add: invalidate_all_cached_functions to redis cache. 

* Add: logging to project and use it in hutils.node. 

* Chg. 

* Add: api http client & refactor api schemas. 

* Add: version checking before registering. 

* Add: panel info api (for now just getting panel version) 

* Add: log level config. 

* Add: new parent as a chlid to child parent after registering chg: node auth. 

* Chg. 

* Del: if. 

* Better: query. 

* Del: extras. 

* Del: set_db parameter. 

* Update xray_api.py. 

* Add: db version for parent configs. 

* Merge branch 'devp-child-parent' of github.com:Iam54r1n4/HiddifyPanel into devp-child-parent. 

* Add: send sync request to childs from parent when needed. 

* Add: request child to sync to hiddify_api.py. 

* Add: sync with parent api for child. 

* Add: child status api for parent. 

* Add: request to register (child side) 

* Add: some apis to child panel named actions these apis allow the parent panel to control the child panel. 

* Add: register parent api used in parent panel to tell a panel register itself with the parent panel, if this api return 200 status code, means the targeted panel registered in parent. 

* Add: authenticate request with panel unique id itself used in child-parent api calls. 

* Add: panel_mode to str_config. 

* Del: old unwanted code. 

* Del: commented commands. 

* Add: set db from parent api response. 

* Add: parent api key. 

* Add: equalize panel unique id and root child unique id. 

* Add: insert data. 

* Del: unused. 

* Merge branch 'hiddify:main' into child_parent_api. 

* Merge branch 'hiddify:main' into child_parent_api. 

* Chg. 

* Merge branch 'child_parent_api' of github.com:Iam54r1n4/HiddifyPanel into child_parent_api. 

* Use: child-parent apis. 

* Merge branch 'child_parent_api' of github.com:Iam54r1n4/HiddifyPanel into child_parent_api. 

* Del: child's apis blueprint (we don't need them as an public api) 

* Move child's apis to hiddify_api.py file. 

* Merge branch 'main' of github.com:hiddify/HiddifyPanel into child_parent_api. 

* Add: to_schmea and from_schema methods to models add: some function to utils. 

* Add: usage api. 

* Add: sync api. 

* Add: register api. 

* Del: unnecessary imports. 

* Add: description to api schemas. 

* Refactor: admin APIs. 

* Refactor: user APIs. 



## v10.14.0 (2024-03-25)

#### Fix

* Backup issue. 

* Bug. 

* Bug. 

* Bug of inactive drivers. 

#### Other

* Add secret. 

* Disable usage for xray when only singbox. 

* Update. 

* Update ui. 

* Optimize user usage. 

* Merge branch 'main' of github.com:hiddify/Hiddify-Panel. 

* Fink 🐦: update translations. 

* Fink 🐦: update translations. 

* Fink 🐦: update translations. 

* Fink 🐦: update translations. 

* Fink 🐦: update translations. 

* Fink 🐦: update translations. 

* Fink 🐦: update translations. 

* Add version to title. 

* Update translations. 



## v10.12.1 (2024-03-20)

#### Fix

* Wireguard update usage bug. 

#### Other

* Merge pull request #185 from Iam54r1n4/devp-patch1. 
  _Fix Wireguard update usage bug_

* Merge pull request #184 from Sovamm/main. 
  _Update translations_

* Fink 🐦: update translations. 



## v10.12.0 (2024-03-19)

#### New

* Add norooz. 

#### Changes

* Hiddify next download urls. 

#### Fix

* Reality ASN checking bug. 

* Tcp brutal. 

* Bug. 

* Proxy status. 

#### Other

* Merge pull request #140 from Iam54r1n4/dev-patch21. 
  _Change hiddify client(next) download urls_

* Merge pull request #179 from MRDOCTOROO/main. 
  _Update translations_

* Fink 🐦: update translations. 

* Merge branch 'hiddify:main' into main. 

* Fink 🐦: update translations. 

* Merge pull request #180 from Iam54r1n4/dev-patch49. 
  _Fix reality ASN checking bug_

* Merge pull request #181 from pjrobertson/macos_link. 
  _Fix 2nd link to mac os download_

* Fix up all URLs for hiddify clash desktop. 
  _See the actual URLs in https://github.com/hiddify/HiddifyClashDesktop/releases - it contains 'v' before the first version number_

* Fix 2nd link to mac os download. 
  _Really fixes #3820 - also makes the code DRY so as to improve maintainability_

* Fink 🐦: update translations. 

* Fink 🐦: update translations. 

* Fink 🐦: update translations. 

* Fink 🐦: update translations. 

* Better auth. 

* Merge pull request #178 from Iam54r1n4/dev-patch48. 
  _Fix sub bug_

* Some refactor for multi node. 

* Update translations. 

* Merge branch 'main' of github.com:hiddify/Hiddify-Panel. 

* Merge pull request #175 from Iam54r1n4/dev-patch46. 
  _Add mixed case domains in client configs_

* Add: mixed case domains in client configs all client don't support mixed case feature internally. 

* Merge pull request #176 from Arbelin94/main. 
  _Update translations_

* Fink 🐦: update translations. 

* Fink 🐦: update translations. 

* Merge pull request #177 from Iam54r1n4/dev-patch47. 
  _Add sending telegram msg to selected users_

* Update user_list.html. 

* Add: sending telegram msg to selected users. 

* Disable redirect for clients. 



## v10.11.1 (2024-03-16)

#### Changes

* Fix bug & refactor. 

* Refactor singbox.py. 

* Complete/improve code. 

#### Other

* Fink 🐦: update translations. 

* Fink 🐦: update translations. 

* Fink 🐦: update translations. 

* Fink 🐦: update translations. 

* Update translations. 

* Remove orig mtproxy, make erlang as defult. 

* Merge pull request #170 from Iam54r1n4/dev-patch43. 
  _Add xray configs_

* Add: xray configs. 



## v10.11.0 (2024-03-15)

#### New

* Auto update translations. 

#### Changes

* Generate essential fields before insert model automatically. 

* Even more refactor. 

* Nice refactor. 

* Refactor. 

* Yet refactoring. 

* More refactoring. 

* Refactor link_maker. 

* Refactor. 

* Refactor. 

* Import. 

#### Fix

* Reality fields. 

* Send httpupgrade proxies to streisand client. 

* Ssh link. 

* Mux parameters in subscription link (v2ray/xray format) according to ray2sing. 

* Subscription links bug. 

* Circular imports. 

* Update-wg-usage bug. 

* Vless|trojan header type bug. 

#### Other

* Merge pull request #174 from er888kh/main. 
  _Update base_singbox_config.json.j2_

* Update base_singbox_config.json.j2. 
  _Correctly bypass geoip and geosite download url.

The default bypass list only includes `githubusercontent.com` but it should also contain `raw.githubusercontent.com`. Note that this problem only manifests in clients which have just recently installed singbox. For those who already had singbox with a working hiddify installation, they already have the cache files and the file updates flawlessly._

* Fink 🐦: update translations. 

* Update translations. 

* Update Translation. 

* Merge pull request #173 from pjrobertson/macos_link. 
  _Fix download link for macos hiddify clash link._

* Fix download link for macos hiddify clash link. Fixes #3820. 

* Merge pull request #172 from Iam54r1n4/dev-patch45. 
  _Fix REALITY fields_

* Fstring is not recognizable. 

* Chg. 

* Chg. 

* Chg. 

* Merge pull request #171 from Iam54r1n4/dev-patch44. 

* Merge pull request #169 from Iam54r1n4/dev-patch41. 
  _Refactor link maker_

* Merge branch 'dev-patch41' of github.com:Iam54r1n4/HiddifyPanel into dev-patch41. 

* Merge branch 'main' of github.com:hiddify/Hiddify-Panel. 

* Merge pull request #165 from Iam54r1n4/dev-patch39. 
  _Fix resend httpupgrade proxies to streisand client again_

* Merge pull request #166 from Iam54r1n4/dev-patch40. 
  _Fix 'pp' parameter from ssh link_

* Update link_maker.py. 

* Del: 'pp' parameter from ssh link. 

* Merge pull request #168 from Iam54r1n4/dev-patch42. 
  _Fix mux(multiplex) parameters in subscription link (v2ray/xray format) according_

* Merge branch 'main' of github.com:hiddify/Hiddify-Panel. 

* Enable cdn ip check. 

* Nonesense. 

* Merge pull request #162 from Iam54r1n4/dev-patch36. 
  _Fix subscription links bug_

* Improve: condition. 

* Merge pull request #163 from Iam54r1n4/dev-patch37. 
  _Add proxy stats button & Fix bug_

* Add: proxy stats button. 

* Merge pull request #164 from Iam54r1n4/dev-patch38. 
  _Fix circular imports_

* Merge pull request #161 from Iam54r1n4/dev-patch34. 
  _Fix user usage bug & Refactor_

* Fink 🐦: update translations. 

* Fink 🐦: update translations. 

* Fink 🐦: update translations. 



## v10.10.20 (2024-03-11)

#### Other

* Enable http upgrade by default. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 



## v10.10.19 (2024-03-10)

#### Other

* Update user front. 



## v10.10.18 (2024-03-10)

#### Changes

* Config.py. 

* Order of sub links. 

#### Fix

* Reality bug. 

* Silly bug. 

* Restart system bug. 

* Ssh proxy link for shadowrocket & streisand clients. 

* Bug in get debug ip. 

#### Other

* Some ui improvement. 

* Merge pull request #158 from Iam54r1n4/dev-patch31. 
  _Fix reality proxy bug_

* Merge pull request #156 from Iam54r1n4/dev-patch28. 
  _Fix debug ip bug_

* Merge pull request #153 from Iam54r1n4/dev-patch28. 
  _Bug fix_

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 



## v10.10.17 (2024-03-07)

#### Other

* Fix issu in mysqlclient. 

* Merge branch 'main' of github.com:hiddify/Hiddify-Panel. 

* Inlang: update translations. 

* Set header type for tcp. 



## v10.10.16 (2024-03-07)

#### New

* Allow change l3 in the proxy list. 

#### Other

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 



## v10.10.15 (2024-03-07)

#### Other

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 



## v10.10.14 (2024-03-07)

#### Fix

* Incompatible types. 

* Buggy database. 

* Bug. 

#### Other

* Force add adimn user. 



## v10.10.13 (2024-03-07)

#### Fix

* Some bugs. 



## v10.10.10 (2024-03-07)

#### New

* Fix translation. 

* Add inlang translation. 

* Add more security for first login. 

* Refactor usage driver. 

* Add mass disable/enable to proxies. 

* Add support for httpupgrade. 

* Add switch for enable/disable ws, grpc, httpupgrade globally. 

* Add shadowsocks2022 support. 

* Add faketls with 2022 shadowsocks model. 

* Add search to proxy details. 

* Show progress details and hide log window. 

* Use fast_enum fix: bugs and refactor. 

* Optimize panel. 

* Add initial virtual child support. 

* Add wireguard. 

* Add indivisual config for relay. 

* Refactor configenum. 

* Customizable message added. 

* Add share link in user admin with qrcode. 

* Handle singbox v1.8 and v1.7. 

* Add insert secret code. 

* Add full backward compatiblity. 

* Add login page. 

* Use slugify. 

* Base class for admin and user models. 

* Check permission for AdminUserApi. 

* Check permission for AdminUsersApi. 

* Account atuhentication approach. 

* Implement custom flask-login for - seperate storing account id in session. 

* Handle new proxy paths (test) 

* Add login_required to user's apis. 

* Redirect old apis url to new url. 

* Use log api for getting logs. 

* JS to get logs files in result.html. 

* Auth.login_required (supports roles) 

* Better handling user change. 

* Add stars. 

* Better exception handling. 

* Add license to api. 

* Add user v2 API. 

* Add link to api. 

* Add api v2. 

* Fix quick stup stuck after restore backup. 

* Add last version of release and beta in make. 

* Add admin path to config. 

* Add admin links. 

* Hide incorrect mode proxies. 

* Filter the payment and big companies to avoid phishing detection in decoy site. 

* Add warp custom sites. 

* Add issue from menu. 

* Add custom CFG path. 

* Fix bug when no backup exist. 

* Add russian lang. 

* Add Russian translation. 

* Add reality port cli. 

* Better usage icon. 

* Add fake domains also. 

* Add hystria and tuic. 

* Add beta pre-release. 

#### Changes

* Don't send httpupgrade proxy to Streisand. 

* Fix format of jinja commands. 

* Refactor code with autopep8. 

* Useragent cache version. 

* Send mux_max_stream in mux parameter. 

* Refactor code. 

* Refactor view logs action. 

* Refactor user. 

* Refactor. 

* Refactor. 

* Show add telegram bot pop up. 

* Bool configs only return bool and others return str. update translations. 

* Refactor. 

* Don't send fragmentation to hiddify-next. 

* Override root admin is disabled by default. 

* Remove unused argument/parameter. 

* Send args in link (asn,mode...) 

* Seperate clash and clashmeta endpoints. 

* All-configs api links. 

* Update configs link. 

* Refactor getting lang. 

* Hide telegram id in add/edit page. 

* Hide histeria port from setting ui. 

* Hysteria link makeri (client link) 

* NOTHING IMPORTANT. 

* Make sessions permanent for two days. 

* Allow backward compatibility. 

* Refactor proxy model. 

* Refactor DailyUsage model. 

* Refactor. 

* Revert links to old format. 

* Update ui. 

* Add full backward compatiblity. 

* Add common_bp. 

* Refactor parent domain model. 

* Refactor DailyUsage. 

* Add backward compatibility. 

* Refactor admin and user model. 

* Refactor. 

* Refactor. 

* Fix role management. 

* Refactor. 

* Hidden old proxy path. 

* Remove duplicate password check. 

* Remove filter_by. 

* Refactor. 

* Admin login links. 

* Api v1 blueprint name. 

* Refactor. 

* APIs links to new format. 

* Refactor. 

* Authenticate user panel endponit with Authorization header even there is cookie. 

* Using server_status log api. 

* Send api calls with cookie instead of ApiKey. 

* Better readability. 

* Basic athentication realm value. 

* Better names. 

* Apiflask authentication to auth_back.py file & remove unused imports. 

* Backward compatibility. 

* Init. 

* New route page. 

* Rename. 

* Remove <user_secret> from routing in blueprint. 

* Authentication. 

* If client sent user/pass we try to authenticate with the user/pass, THEN we check session cookies. 

* Use hiddify-manager/common/commander.py instead of running the scripts directly. 

* Version parameter type to int in ip.py functions fix: typo and bugs. 

* Make ip_utils a package. 

* Get ip approach & validation in DomainAdmin.py. 

* Show xui_importer error if occurred. 

* Short api. 

* Ui files. 

* Use apiflask abort. 

* Change AdminDTO to AdminSchema. 

* Better naming. 

* Reorganize domain ports. 

* Update hysteria2 link. 

* Update hiddify next download link. 

#### Fix

* Fragment issue. 

* Bug. 

* Bug in checking is telegram proxy enable process. 

* Changing telegram proxy program. 

* Bug. 

* Fragment bug. 

* Exception when there is no valid domain. 

* Don't let user create invalid domains. 

* Unrequired fields in api (patch method) 

* Domain bug. 

* Bug. 

* Incorrect type ip addr. 

* Ssh server. 

* Release message. 

* Custom usage trojan. 

* Setting telegram web hook. 

* Bug. 

* Csrf check. 

* Shadowsocks bug. 

* Translation issues. 

* Inlang. 

* Jinja char prefix. 

* Update usage bug. 

* Bug. 

* Bug & refactor. 

* Hiddifynext 14 version configs fields. 

* Add user api (current_usage_GB field) 

* Bug took 3 hours. 

* Bug. 

* Url encode space seperated user names. 

* Change decoy_domain in first/quick setup page. 

* Bug. 

* Bug. 

* Dependency issue. 

* Show force cdn ip. 

* Vless trojan protocol headerType parameter in streisand. 

* Mux to be compatible with streisand|shadowrocket clients & fix fragment in shadowrocket. 

* Is telegram_enable field in api. 

* Admin log. 

* Admin api bug. 

* Bug. 

* Backup bug. 

* Develop backup bug. 

* Backup resources bug. 

* Bugs. 

* Bug. 

* Bug. 

* Bug. 

* Bug. 

* Bug. 

* Bug. 

* Fragemnt. 

* Wireguard key generation. 

* Bug. 

* Disable redirect on import config. 

* Bug when usage iis null. 

* Import bug. 

* Ui. 

* Not showing reality and fake domains. 

* No success pop up. 

* Singbox fg parameter sending. 

* Backup restore bug. 

* Some config related issues. 

* Referrer only for same origin. 

* Bug when new domain changed. 

* Api key bug. 

* Anonymous account bug. 

* Ua bug. 

* Update translation. 

* Fragmentation & mux. 

* Mtproxies link. 

* Bug. 

* Backup & auto ip selector bug. 

* Bug. 

* Show sub link as profile url. 

* Wireguard link. 

* Bug in downloading backup. 

* Show log in status page by default. 

* Getting log file & refactor. 

* Silly db bug. 

* Proxies bug. 

* Bugs/typos. 

* Permission. 

* Send telegram message. 

* Bugss. 

* Child bug. 

* Bugs. 

* Bug. 

* Req. 

* Bug. 

* Bug. 

* Mtproxies api. 

* Mtprotoproxy library link. 

* Xray fg. 

* Fragmentation for other clients except hiddify-next. 

* Get app icon url bug. 

* Typo. 

* Bug in wireguard. 

* Bug. 

* Bug. 

* Bugs. 

* Bug. 

* Translation bug in babel. 

* Bug. 

* Bug. 

* Telegram sending msg bug & babel. 

* Telegram_id bug. 

* Bug in domain. 

* Telegram id. 

* Better comment. 

* Report not defined bug. 

* Typo. 

* Send tls tricks only if proxy is cdn and client supports. 

* Bug chg: refactor. 

* Showing default mux_protocol in ui. 

* Bug. 

* Import bug. 

* Typo. 

* Bug. 

* Bug. 

* Bug in user id. 

* Auth bug. 

* Exception in account. 

* Locale bug. 

* Agent admin permission. 

* User panel lang. 

* Send message to admin's users itself. not to other admins. 

* Telegram id active representationo add: telegram id field to user edit/add page. 

* Send message to user in telegram. 

* Bug. 

* Useragent echo. 

* Singbox 1.8. 

* Redis url. 

* Bug in release. 

* Bug for hiddify next. 

* Hysteria2 bug. 

* Bug in singbox. 

* Bug. 

* Typo. 

* Don't show progress bar for update usage too. 

* Bug in getting configs. 

* Don't show progress bar for restart/reset too. 

* Don't show progress bar in /status/ 

* Progress bar. 

* Lang. 

* Bug. 

* Bug. 

* Bug. 

* Bug in fill_username. 

* Empty admin message. 

* Compatibility issue with old version. 

* Bug. 

* Bug. 

* Bug in singbox 1.7. 

* Hiddify client version. 

* Bug. 

* Admin link bug. 

* Bug. 

* Bug in singbox config. 

* Limited length of username and password. 

* Issue in updating ua. 

* Fix: login by uuid@domain.com. 

* Bug. 

* All config bugs. 

* Singbox. 

* Deep link url. 

* Auth. 

* Typo. 

* Typo. 

* Typo. 

* Json serializer bug. 

* Bug in useragent. 

* Remove print. 

* Remove prints. 

* Bugs, refactor changes, remove unneccessary dependency to flask_login. 

* Bug. 

* Bug. 

* Bug. 

* Backward compatiblity. 

* Bug. 

* Bug. 

* Bugs. 

* Bugs. 

* Backward compatibility issues. 

* Bugs. 

* Telegram get_usage_data user link. 

* Admin/user APIs (validation,parenting,recursive fetching) 

* Bugs and add login blue print. 

* Static path. 

* Bugs. 

* User bug. 

* Proxy path validation. 

* Admin me api. 

* Bug. 

* Bug in QuickSetup. 

* Auto removing UUIDs from api requests. 

* Short api again. 

* Short api. 

* Api v1 routing. 

* Remove user/pass from short api link. 

* Api v1 telegram endpoints. 

* Backward compatibility. 

* Bug. 

* Typo in redirect.html file. 

* Add just proxy_path_admin and proxy_path_client. 

* Disable CORS for all endpoints and enable it just for adminlog api for now. 

* Domain in api. 

* Better account type selection in parse_auth_id. 

* Typo & imports. 

* Typo del: unused function. 

* Init_db filling user/admin username|passowrd fields. 

* Fill username & password in user/admin creation. 

* Bug. 

* Bug & authenticate api calls with session cookie. 

* New.html assests link. 

* Backward compatibility. 

* Bug. 

* First try to authenticate with HTTP Authorization header value then check the user session data. 
  _Think user is authenticated as A1 then they want to login as A2 on same
domain. in this case we should keep our eye on header not session.
because session is authenticated by A1 but now we want to authenticate
with A2_

* /admin/adminuser/ links username password bug. 

* Fix: accept authentication link to login(eg. https://username:password@domain.com/path) 

* No need to send g.proxy_path to templates (jinja has it) 

* Merging conflicts. 

* Status js log file call to use api. 

* Bug. 

* Creating empty session(in redis) for every request. 

* Unboundlocalerror bug. 

* Remove links with uuid. 

* Admin link in invalid proxy. 

* Backward compatibility. 

* Setup session data for admin. 

* Using g.account instead of g.user/g.admin. 

* Add authentication(role-based) for ModelView classes. 

* Basic authentication verify password function. 

* Rename. 

* Short_api. 

* Info api profile title. 

* Typo. 

* Profile name. 

* Remove run commander.py with "sudo python3" 

* Backup restoring. 

* Bug and refactor. 

* Bug. 

* Run_commander.py. 

* User apis bugs. 

* Typo. 

* Mistake. 

* Ip_utils imports. 

* Get_interface_public_ip (return [] instead of None) 

* Init_db bug. 

* Xui importer. 

* Ios bug. 

* Exception handle. 

* Bugs. 

* Import bug. 

* Bug and add description. 

* Change expire_in variable from minutes to seconds. 

* Hiddify_next.ico. 

* Bug in apiflask. 

* Security issue. 

* Bug. 

* Bug. 

* Heart icon. 

* Bug in user 'me' api. 

* Flask_migrate common errors. 

* Could not build url for endpoint 'admin.static' error. 

* Https://github.com/hiddify/HiddifyPanel/pull/45#discussion_r1390457377. 

* Https://github.com/hiddify/HiddifyPanel/pull/45#discussion_r1390456353. 

* User short link showing page. 

* Typo. 

* Proxy not updated  after delete. 

* Bug. 

* Security concern. 

* Permission issue. 

* Bug in new domain. 

* Domains not removed. 

* Domains in mtproxy. 

* Bug in user.py. 

* Get telegram bot in get_common_data method. 

* Backup restore. 

* Bug in report issue. 

* Multiple ip. 

* Common.py bug. 

* Admin link. 

* Admin link bug. 

* Bug in decoy selector. 

* Bug in clean install. 

* Typo. 

* Not preserving admin uuid when upgrade. 

* Bug. 

* Vmess bug. 

* Branding free text. 

* Grpc bug in singbox. 

* Grpc h2 bug. 

* Reality grpc  bug in singbox. 

* Telegram admin bot bug. 

* Bug in error report. 

* Reality bug. 

* Bug. 

* Agent bug. 

* Bug. 

* Bug. 

* User add bug. 

* Grpc bug. 

* Bug. 

* No commit message. 

* Typo. 

* Hysteria link. 

* Translation issue. 

* Typo. 

* Ipv6 ::1. 

* Bug in not restoring allowed subdomain. 

* Search and sort in user page. 

* Change in modes. 

* Bug in port. 

* Proto. 

* Tls bug. 

* Bug. 

* Typo. 

* Bug. 

* Bug in get singbox active users. 

* Setting issue. 

* Always shows error in dev version. 

* Child id. 

* Bug in cyclic loop. 

* Bugs in upgrading database. 

* Update enums automatically. 

* Owner. 

* Short. 

* Import old configs bug. 

* Shadowtls singbox. 

* Bugs. 

#### Other

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Merge branch 'main' of github.com:hiddify/Hiddify-Panel. 

* Inlang: update translations. 

* Temporary change restart for telegram proxies. 

* Merge pull request #151 from Iam54r1n4/dev-patch27. 
  _Fix telegram proxy bug_

* Update config_enum.py. 

* Update. 

* Merge branch 'main' of github.com:hiddify/Hiddify-Panel. 

* Inlang: update translations. 

* Update  translation. 

* Inlang: update translations. 

* Update. 

* Inlang: update translations. 

* Update. 

* Update translation. 

* Update. 

* Update translation. 

* Merge branch 'main' of github.com:hiddify/Hiddify-Panel. 

* Merge pull request #149 from Mrclocks/main. 
  _Update translations_

* Inlang: update translations. 

* Merge pull request #150 from Iam54r1n4/dev-patch26. 
  _Fix bugs_

* Merge pull request #148 from Iam54r1n4/dev-patch24. 
  _Fix bugs_

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Inlang: update translations. 

* Makeing unified version. 

* Disable changing proxy details. 

* Merge pull request #147 from Iam54r1n4/fix-tg-bot. 
  _Fix setting telegram web hook_

* Reformat. 

* Disable csrf globally. 

* Merge pull request #145 from Iam54r1n4/up-trans. 
  _inlang: update translations: fix missing translations_

* Merge branch 'main' into up-trans. 

* Add modal for quicker editing. 

* Inlang: update translations. 

* Update translation. 

* Merge branch 'main' of github.com:hiddify/Hiddify-Panel. 

* Inlang: update translations. 

* Merge branch 'hiddify:main' into up-trans. 

* Inlang: update translations. 

* Update translation. 

* Inlang: update translations. 

* Inlang: update translations. 

* Update translations. 

* Update. 

* Update translations. 

* Inlang: update translations. 

* Update translations. 

* Merge pull request #144 from Iam54r1n4/fix-babel-translation. 
  _Fix extracting babel .pot file data from the html files_

* Merge pull request #143 from Iam54r1n4/dev-patch23. 
  _Fix update usage bug_

* Merge pull request #142 from Iam54r1n4/dev-patch23. 
  _Fix url encoding & decoy domain in first setup_

* Improve: better url encoding. 

* Merge pull request #141 from Iam54r1n4/dev-patch22. 
  _Fix all-configs api bug_

* Temporaryfix of translations. 

* Merge branch 'main' of github.com:hiddify/Hiddify-Panel. 

* Merge pull request #138 from Iam54r1n4/dev-patch19. 
  _Fix showing force cdn_

* Merge pull request #139 from Iam54r1n4/dev-patch20. 
  _Fix vless trojan protocol headerType parameter in streisand_

* Update link_maker.py. 

* Improve: condition. 

* Merge pull request #137 from Iam54r1n4/dev-patch18. 
  _Fix admin log bug & refactor code_

* Del: unused import. 

* Merge branch 'main' into dev-patch18. 

* Merge pull request #136 from Iam54r1n4/dev-patch17. 
  _Dev patch17_

* Merge pull request #135 from Iam54r1n4/dev-patch16. 
  _Fix telegram_enable field in api_

* Chg. 

* Merge pull request #134 from Iam54r1n4/dev-backup. 
  _add: childs to backup_

* Add: childs to backup. 

* Merge pull request #133 from Iam54r1n4/dev-backup. 
  _fix: develop backup bug_

* Merge branch 'main' into dev-backup. 

* Disable basic auth due to unsupported by safari. 

* Merge branch 'main' of github.com:hiddify/Hiddify-Panel. 

* Merge pull request #128 from Iam54r1n4/wireguard-driver. 
  _Add wireguard driver_

* Update wireguard_api.py. 

* Chg. 

* Merge branch 'hiddify:main' into wireguard-driver. 

* Merge pull request #132 from Iam54r1n4/dev-patch15. 
  _fix: fragemnt_

* Merge branch 'hiddify:main' into wireguard-driver. 

* Merge pull request #131 from Iam54r1n4/dev-patch14. 
  _fix: wireguard key generation_

* Chg. 

* Add: wireguard driver. 

* Merge branch 'main' of github.com:hiddify/Hiddify-Panel. 

* Merge pull request #129 from Iam54r1n4/dev-patch12. 
  _Add user name to configs links_

* Add: user name to profile url. 

* Add: user name to configs links. 

* Merge pull request #130 from Iam54r1n4/dev-patch13. 
  _Fix import bug_

* Update translations andd db version. 

* Update translation. 

* Merge branch 'main' of github.com:hiddify/Hiddify-Panel. 

* Merge pull request #127 from Iam54r1n4/dev-patch11. 
  _fix: singbox fg parameter sending_

* Merge branch 'main' of github.com:hiddify/Hiddify-Panel. 

* Merge pull request #126 from Iam54r1n4/dev-patch10. 
  _Delete admin telegram_proxy_enable & speedtest_enable api fields_

* Del: admin telegram_proxy_enable & speedtest_enable api fields. 

* Remove any refere from urls. 

* Merge pull request #125 from Iam54r1n4/dev-patch10. 
  _Add speetest & telegram proxy availability to api_

* Add: speetest & telegram proxy availability to admin "/me" api. 

* Add: speetest & telegram proxy availability to user "/me" api. 

* Merge pull request #123 from Iam54r1n4/dev-patch7. 
  _fix: ua bug_

* Merge branch 'main' into dev-patch7. 

* Merge pull request #124 from Iam54r1n4/dev-patch9. 
  _Fix fragmentation & mux_

* Merge branch 'main' into dev-patch9. 

* Remove user_agent cache and fix typo. 

* Merge branch 'main' of github.com:hiddify/Hiddify-Panel. 

* Merge pull request #122 from Iam54r1n4/dev-patch9. 
  _Fix mtproxies link_

* Merge pull request #121 from Iam54r1n4/dev-patch8. 
  _Fix backup restoring & auto ip selector bug_

* Merge pull request #119 from Iam54r1n4/dev-patch6. 
  _Fix show sub link as profile url_

* Chg. 

* Merge pull request #120 from Iam54r1n4/dev-patch7. 
  _Fix wireguard link_

* Chg. 

* Chg. 

* Merge pull request #117 from Iam54r1n4/dev-patch4. 
  _Fix bug in downloading backup_

* Merge pull request #118 from Iam54r1n4/dev-patch5. 
  _Show log in status page by default_

* Merge pull request #116 from Iam54r1n4/dev-patch3. 
  _Fix getting log file after quick setup_

* Merge pull request #115 from Iam54r1n4/dev-patch2. 
  _Fix db bool/str config tables bug_

* Update translations. 

* Refactor elements in useradmin. 

* Merge pull request #114 from Iam54r1n4/dev-patch. 
  _Fix bugs/typos_

* Merge pull request #113 from Iam54r1n4/bug-fix. 

* Fix bugs. 

* Enable cache again. 

* Big refactor. 

* Increase session lifetime to 10 days. 

* Merge. 

* Merge pull request #111 from Iam54r1n4/fix-mtproxy. 
  _fix: mtprotoproxy library link_

* Merge pull request #109 from Iam54r1n4/fix-xray-fg. 
  _fix: fragmentation_

* Merge pull request #110 from Iam54r1n4/bug-fix. 
  _Fix client app icon bug_

* Merge pull request #107 from Iam54r1n4/refactor_configenum. 
  _Complete configenum refactoring_

* Refactor: configenum complete. 

* Merge pull request #106 from Iam54r1n4/refac-configenum. 
  _Refactor config_enum_

* Update config_enum.py. 

* Refactor: config enum. 

* Merge pull request #105 from Iam54r1n4/tel_bug. 
  _fix: telegram sending msg bug & babel_

* Force https and basic auth for admins. 

* Update cache to 3.0.0. 

* Merge pull request #101 from Iam54r1n4/bug-fix. 
  _Fix telegram_id bug_

* Merge pull request #102 from Iam54r1n4/refactor-xui_importer. 
  _Refactor xui importer_

* Merge branch 'main' into refactor-xui_importer. 

* Merge pull request #103 from Iam54r1n4/refactor-hiddifypy. 
  _Refactor hiddify.py and hutils_

* Refactor: hiddify.py & type hint. 

* Refactor: network. 

* Refactor: hiddify.py system. 

* Refactor: xui importer. 

* Merge branch 'main' of github.com:hiddify/Hiddify-Panel. 

* Merge pull request #100 from Iam54r1n4/refactor-hutils. 
  _Refactor hutils_

* Refactor: github issue generator. 

* Refactor: hutils/hiddify flask & fix bug. 

* Merge pull request #99 from Iam54r1n4/refactor-hutils. 
  _Refactor hutils_

* Refactor: hutils convert. 

* Refactor: hutils random. 

* Refactor: hutils encode. 

* Refactor: hutils auth. 

* Refactor: hutils json. 

* Disable proxy create. 

* Add uwsgi to req. 

* Merge pull request #96 from Iam54r1n4/xray-cfg. 
  _Add tls fragmentation & mux parameters to subscription's links for xray_

* Add: tls fragmentation & mux parameters to subscription's links for xray. 

* Merge pull request #97 from Iam54r1n4/singbox-mux. 
  _Fix bug in sending singbox client's config_

* Merge pull request #95 from Iam54r1n4/singbox-mux. 
  _Add Singbox multiplex & tls_fragment object to configs (client-side)_

* Add: tls padding to singbox client's config. 

* Merge branch 'singbox-mux' of github.com:Iam54r1n4/HiddifyPanel into singbox-mux. 

* Merge branch 'hiddify:main' into singbox-mux. 

* Add: tls fragment to singbox client side config file if the client supports. 

* Add: singbox multiplex object to configs (client-side) 

* Remove sysout. 

* Refactor: account and others. 

* Update. 

* Update lang. 

* Merge pull request #94 from Iam54r1n4/fix-agent-role. 
  _fix: agent admin permission_

* Merge pull request #91 from Iam54r1n4/new-links. 
  _Add new config endpoints_

* Merge pull request #92 from Iam54r1n4/fix-lang. 
  _Fix lang_

* Add: new config links. 

* Merge pull request #93 from Iam54r1n4/tel_bug. 
  _Fix telegram id bugs_

* Merge branch 'main' of github.com:hiddify/Hiddify-Panel. 

* Merge pull request #89 from Iam54r1n4/mux. 
  _Add multiplexer config fields_

* Change defaults for mux. 

* Fix the locale generated dynamically. 

* Add: validation for mux fields. 

* Add: db version for mux fields. 

* Add: mux new fields. 

* Merge pull request #90 from Iam54r1n4/tel_bug. 
  _Fix sending message to user in with telegram bot_

* Merge pull request #88 from Iam54r1n4/validation. 
  _Add validation for tls tricks and  hysteria new fields_

* Add: validation for hysteria fields. 

* Add: tls tricks validations. 

* Better singbox config. 

* Remove: print. 

* Merge pull request #87 from Iam54r1n4/hysteria2. 
  _Hysteria2 link maker dynamically with DB (client side link)_

* Add: todo. 

* Merge pull request #86 from Iam54r1n4/hysteria2. 

* Add: hysteria2 setting to database. 

* Merge pull request #85 from Iam54r1n4/tls-trick. 
  _Bug fix_

* Merge pull request #84 from Iam54r1n4/domain-chg. 

* Add: extra_params field to domain model. 

* Merge pull request #83 from Iam54r1n4/tls-trick. 
  _add: tls fragment fields_

* Add: tls_trick config category. 

* Add: tls fragment fields in db. 

* Merge pull request #82 from Iam54r1n4/bug-fix. 

* Update: ui. 

* Remove geoip for singbox 1.8. 

* Merge. 

* Merge branch 'main' of github.com:hiddify/Hiddify-Panel. 

* Merge pull request #81 from er888kh/patch-3. 
  _Update hiddify.py_

* Update hiddify.py. 
  _Guard against concatenation with non-string host values (such as IP address)_

* Remove temporary access, refactor panel links, refactor user.py. 

* Merge pull request #76 from Iam54r1n4/refactor-proxy. 
  _Refactor proxy model_

* Merge pull request #77 from Iam54r1n4/refactor-parent-domain. 
  _Refactor parent domain_

* Merge branch 'main' into refactor-parent-domain. 

* Merge pull request #80 from Iam54r1n4/refactor-daily-usage. 
  _Refactor DailyUsage model_

* Login by uuid@domain.com/path/l. 

* Remove old user_agent. 

* Merge pull request #78 from Iam54r1n4/fix-auth. 
  _fix: typo_

* Merge branch 'main' into fix-auth. 

* Update ui. 

* Update ui. 

* Update translation. 

* Update version. 

* Merge pull request #74 from Iam54r1n4/auth. 
  _Better role management & api validating/parenting/recursiving & refactoring models_

* Merge branch 'auth' of github.com:Iam54r1n4/HiddifyPanel into HEAD. 

* Merge pull request #73 from Iam54r1n4/auth. 
  _Auth_

* Merge branch 'hiddify:main' into auth. 

* Merge pull request #72 from Iam54r1n4/auth. 
  _Implement session authentication (removing uuid from url)_

* Add: AccountType enum for sake of readability(will be used more) 

* Del: duplicate function. 

* Add: get by username password. 

* Del: unused var. 

* Using: proper using of proxy path (for panel links) 

* Clean: unused var. 

* Add: new fields to str_config(proxy paths) 

* Del: using g.account.uuid instead of g.account_uuid. 

* Refactor. 

* Add: user/pass to hiddifypanel admin-links command(cli) 

* Add: user/pass to user admin links. 

* Clean up. 

* Add: login_required to quicksetup. 

* Add: authentication for user panel. 

* Add: user:pass to non-secure link too. 

* Add: user:pass to /admin/adminuser/ links. 

* Add: new format of domain showing (https://user:pass@domain.com) 

* Add: get current logged account apikey (draft) 

* Merge commit '26b0713eba52700902e5b530b62a276e3d7dae0a' into auth. 

* Using: new login_required. 

* Add: role property to user and admin models & implement Role enum new: override user/admin get_id method. 

* Using flask_login instead of old authenticator. 

* Add: flask_login & add flask_login.UserMixin to User and AdminUser models. 

* Support app changes. 

* Add: CORS for javascript calls. 

* Add: admin log api. 

* Add: auth for apps api. 

* Merge branch 'auth' of github.com:Iam54r1n4/HiddifyPanel into auth. 

* Merge pull request #71 from Iam54r1n4/fix-apps-api. 
  _fix: unboundlocalerror bug_

* Update ui. 

* Merge pull request #70 from Iam54r1n4/main. 
  _fix: info api profile title & short api expire time_

* Add: server-side(redis) session instead of client-side. 

* Add: redirect_to_user.html. 

* Add: role authentication for views. 

* Add: api auth, basic auth, old url backward compatibility middlewares chg: g.user and g.admin to g.account. 

* Add: some functions in utils. 

* Add: admin route backward compatibility. 

* Add: athentication with session. 

* Using non-assci name in building username because we send username and password with base64 encoding, so we're not limited to assci. 

* Add: auth to admin panel endpoints. 

* Refactor: user apis. 

* Add: get_user_roles to authentication.py. 

* Add: auth to admin apis. 

* Add: username & password to user model and admin model - filling the username and password (password saved in database as   plaintext) 

* Add: auth to api (incomplete) 

* Update ui. 

* Merge pull request #69 from Iam54r1n4/main. 
  _fix: profile title_

* Merge branch 'hiddify:main' into main. 

* Merge branch 'main' of github.com:Iam54r1n4/HiddifyPanel. 

* Update ui. 

* Update. 

* Merge pull request #68 from Iam54r1n4/main. 

* Merge branch 'hiddify:main' into main. 

* Update. 

* Merge branch 'main' of github.com:hiddify/Hiddify-Panel. 

* Merge pull request #67 from Iam54r1n4/commander. 

* Update ui. 

* Merge pull request #66 from Iam54r1n4/commander. 
  _Using commander.py_

* Merge branch 'hiddify:main' into commander. 

* Merge pull request #65 from Iam54r1n4/xui_importer. 

* Update: cli. 

* Update: using commander.py apply-user instead of running install.sh apply_users directly. 

* Update: apply_users command. 

* Update: using commander.py get-cert instead of using get-cert.sh directly. 

* Update: run_commander. 

* Merge pull request #64 from Iam54r1n4/fix-user-apis. 
  _Fix user apis_

* Add: nekobox app to ../apps/ api (in android platform) 

* Update version. 

* Update ui. 

* Add new ui. 

* Merge pull request #61 from Iam54r1n4/main. 
  _refactor: utils and other things_

* Add: version parameter type. 

* Move clean_ip to hutils/auto_ip_selector better imports. 

* Refactor: add types to funcitons. 

* Del: myip & myipv6 variables. 

* Merge pull request #60 from Iam54r1n4/main. 
  _fix: init_db bug_

* Merge pull request #59 from Iam54r1n4/xui_importer. 
  _Xui importer_

* Add: xui importer cli. 

* Add: xui importer. 

* Update translations. 

* Update translations. 

* Install app. 

* Update. 

* Merge pull request #56 from er888kh/main. 
  _Check all IP addresses while adding a domain_

* Make public ip finding more robust. 

* Check all ip addresses when adding domains. 

* Add missing dependency. 

* Merge pull request #58 from Iam54r1n4/main. 
  _fix: import bug_

* Merge pull request #53 from Iam54r1n4/refactor_api. 
  _Refactor user & admin APIs_

* Del: unnecessary imports. 

* Add: description to api schemas. 

* Refactor: admin APIs. 

* Refactor: user APIs. 

* Merge pull request #52 from Iam54r1n4/reform_apps_api. 
  _Reform apps api_

* Merge branch 'reform_apps_api' of github.com:Iam54r1n4/HiddifyPanel into reform_apps_api. 

* Merge pull request #51 from Iam54r1n4/reform_apps_api. 
  _Reform apps api_

* Merge branch 'hiddify:main' into reform_apps_api. 

* Merge pull request #50 from Iam54r1n4/reform_apps_api. 
  _Reform apps api_

* Reform: apps api. 

* Merge pull request #48 from Iam54r1n4/main. 
  _Add apps api_

* Reform: apps api. 

* Add: client apps icon for apps api. 

* Api things - change dto suffixes to Schema - add apps api - add expire_in field in short api. 

* Merge branch 'main' of github.com:Iam54r1n4/HiddifyPanel. 

* Merge branch 'hiddify:main' into main. 

* Merge pull request #47 from MichaelUray/main. 
  _Update UserAdmin.py_

* Update UserAdmin.py. 
  _Shows Telegram icons for all users in the admin panel, if Telegram is enabled.

Users which are not registered for Telegram are shown with greyed out disabled buttons, registered users with blue buttons.
It is a visual improvement to have all users aligned in the table._

* Merge branch 'main' of github.com:Iam54r1n4/HiddifyPanel. 

* Merge branch 'hiddify:main' into main. 

* Add: 'api/v2/admin/server_status/ api. 

* Add: "lang" field to admin '/me/' api DTO. 

* Create database tables with flask_migrate. 

* Add: "api/v2/admin/me" & "api/v2/user/me" api. 

* Merge pull request #46 from Iam54r1n4/main. 
  _remove UserLang duplicated defination_

* Remove duplicated definations. 

* Merge pull request #45 from Iam54r1n4/main. 
  _Complete user api_

* User area APIs tested and fixed. 

* Edit: create a jinja template for github isuee. 

* Add: lang field to User model. 

* Merge pull request #44 from er888kh/patch-1. 
  _Update requirements.txt_

* Update requirements.txt. 
  _Add missing dependency flask-apispec_

* Update. 

* Add def lang to info and tags to all-configs. 

* Better mtproxy. 

* Review code. 

* Merge pull request #42 from Iam54r1n4/main. 

* Merge github.com:hiddify/HiddifyPanel Add user.py api. 

* Fix typo. 

* Refactor github issue things. 

* Merge branch 'main' of github.com:Iam54r1n4/HiddifyPanel. 

* Add json5. 

* Hide v2ray configs. 

* Rm old. 

* Add six. 

* Add default warp_sites. 

* Merge branch 'main' of github.com:Iam54r1n4/HiddifyPanel. 

* Fix version in the dependencies. 

* Change name to hiddify manager. 

* Add po to json convertor. 

* Update name to hiddify manager. 

* Merge pull request #41 from Iam54r1n4/main. 
  _Internal server error issue_

* Feature: implement issue generator for internal server error (500.html) 

* Add: github_issue_generator.py. 

* Merge pull request #40 from pjrobertson/main. 
  _Translation Improvements_

* Further translation improvements. 

* Fix Chinese User UI for iOS + English slight modification. 

* Merge pull request #39 from pjrobertson/main. 
  _中国人 > 简体中文_

* 中国人 > 简体中文. 

* Remove: release_old. 

* Add tuic and hysteria to configs. 

* Fix. 

* Add hidden char. 

* Remove reality servernames as it is not really useful. 

* Add hysteria2 link. 

* Merge branch 'main' of github.com:hiddify1/HiddifyPanel. 

* Merge pull request #32 from elia07/hiddifyDevelop. 
  _fix creating new user via api, add delete api for deleting users_

* Fix creating new user via api, add delete api for deleting users. 

* Merge pull request #29 from er888kh/main. 
  _Generate X25519 keys using `python-cryptography`_

* General code refactor and optimization. 
  _Improve UUID checking_

* Optimize more imports. 

* Optimize imports. 

* Generate X25519 keys using `python-cryptography` 

* Remove not needed configs. 

* Update tuic link. 

* Update master. 

* Update tuic. 

* Remove utls in tuic and hystria. 

* Add tuic link and clashmeta. 

* Fix zero. 

* Add no-gui for update. 

* Merge branch 'v8' 

* Better upgrading database. 

* Better manage override admin. 

* Merge branch 'main' of github.com:hiddify1/HiddifyPanel. 

* Merge pull request #26 from mortza/fix-api-endpoints. 
  _Fixed filtering resources_

* Fixed filtering resources. 
  _Fixed user and admin filtering using get parameter_

* Merge pull request #23 from er888kh/main. 
  _Block QUIC to improve performance_

* Fix formatting. 

* Block QUIC to improve performance. 

* Update to v8 changes. 

* Merge branch 'v8' 

* Disable cache during update. 

* Convert old db to new. 

* Add pysql req. 



## 8.8.99 (2024-03-02)

#### Fix

* Bug (latest release on v8) 



## 8.8.96 (2024-02-21)

#### New

* Add more security for first setup. 

#### Fix

* Log file name bug. 

#### Other

* Merge pull request #104 from Iam54r1n4/v8. 
  _fix: log file name bug_



## 8.8.95 (2024-01-22)

#### Fix

* No admin bug. 



## 8.8.94 (2024-01-16)

#### Fix

* Singbox1.8. 



## 8.8.93 (2024-01-15)

#### Other

* Better singbox config. 



## 8.8.92 (2024-01-14)

#### Fix

* Bug for hiddify next. 



## 8.8.91 (2024-01-13)

#### Fix

* Bug in singbox. 



## 8.8.9 (2024-01-13)

#### Fix

* Bug in singbox 1.8. 



## 8.8.8 (2024-01-09)

#### Fix

* User agent issue for singbox 1.7 and hiddify next. 



## 8.8.7 (2024-01-09)

#### Fix

* Singbox 1.8 issue. 



## 8.8.6 (2024-01-09)

#### Fix

* Not import in hiddify bug. 



## 8.8.5 (2024-01-09)

#### Fix

* Bug in user agent. 



## 8.8.3 (2024-01-09)

#### New

* Add auto support for singbox 1.8 and 1.7. 

#### Fix

* Validation error bug. 

#### Other

* Merge pull request #62 from Iam54r1n4/v8. 
  _fix: validation error bug_



## 8.8.2 (2023-11-26)

#### Other

* Merge pull request #57 from Iam54r1n4/v8. 
  _fix bug in admin.py_

* Fix bug in admin.py. 

* Merge pull request #55 from Iam54r1n4/v8. 
  _fix bug in admin.py_

* Fix bug in admin.py. 



## 8.8.1 (2023-11-22)

#### Other

* Allow incompatible server names for reality. 



## 8.8.0 (2023-11-22)

#### Other

* NEW: allow reality to be incorrect. 



## 8.7.1 (2023-11-02)

#### Fix

* Bug. 



## 8.7.0 (2023-11-02)

#### Fix

* Api issues and resolve security issue. 



## 8.6.11 (2023-10-19)

#### Fix

* Req issue. 



## 8.6.8 (2023-10-12)

#### Fix

* Bug in russian lang. 



## 8.6.7 (2023-10-12)

#### New

* Add russian translation. 

#### Fix

* Add domain bug. 



## 8.6.6 (2023-10-08)

#### Changes

* Update hiddify next links. 



## 8.6.4 (2023-10-06)

#### New

* Add hidden chars. 

#### Fix

* Bug in translation. 



## 8.6.2 (2023-10-02)

#### Fix

* Backup? 

* Has update. 



## 8.6.1 (2023-09-13)

#### Other

* Link to right repo. 



## 8.6.0 (2023-09-13)

#### New

* Add beta release. 

#### Fix

* User count in sub admins. 

* Restore multiple admin types. 



## 8.5.3 (2023-09-12)

#### Fix

* Bug. 



## 8.5.2 (2023-09-12)

#### New

* Add reality h2. 



## 8.5.1 (2023-09-12)

#### Fix

* Bug in change reality id. 

* Translation. 



## 8.5.0 (2023-09-11)

#### Fix

* Backup, override owners. 

* Port already used. 

#### Other

* Fix api get uuid. 

* Update to latest hiddify next release. 



## 8.4.2 (2023-09-09)

#### Fix

* Autocdn ip. 



## 8.4.1 (2023-09-09)

#### New

* Add singbox user detector. 



## 8.4.0 (2023-09-08)

#### Fix

* Speed issue. 

* Speed issue in adding users. 



## 8.3.9 (2023-09-06)

#### Fix

* TB bug. 



## 8.3.8 (2023-09-04)

#### Fix

* V2ray typo. 



## 8.3.7 (2023-09-04)

#### New

* Change usage to TB if more than 1TB. 

#### Fix

* V2ray config. 



## 8.3.6 (2023-09-03)

#### Fix

* Bug in reality grpc apply config. 



## 8.3.5 (2023-09-03)

#### Fix

* Singbox bug. 



## 8.3.4 (2023-09-03)

#### Fix

* Reality singbox. 

#### Other

* Add Streisand deep link. 



## 8.3.3 (2023-09-02)

#### Changes

* Disable firewall by default. 

#### Other

* Add quic in singbox configs. 



## 8.3.2 (2023-08-31)

#### Fix

* Singbox hiddify. 

* Shadowsocks. 



## 8.3.1 (2023-08-31)

#### Fix

* Manifest bug. 

#### Other

* Adding ssh singbox config in all configs. 

* Remove last_version. 



## 8.3.0 (2023-08-31)

#### Other

* Invalidate cache in start. 



## 8.2.4 (2023-08-31)

#### Other

* Disable indexing by search engings. 

* Remove user secret from static files. 

* Make sure cache will be empty. 



## 8.2.3 (2023-08-30)

#### Other

* Fox" bug. 



## 8.2.2 (2023-08-30)

#### Fix

* Typo for quick settings. 



## 8.2.1 (2023-08-30)

#### Fix

* Short link. 



## 8.2.0 (2023-08-30)

#### Fix

* Utls in shadowtls. 



## 8.1.9 (2023-08-30)

#### Other

* Fix singbox comment. 

* Remove profile name. 



## 8.1.8 (2023-08-30)

#### Other

* Remove ssh singbox from all-configs. if your ssh server is enable your user can still use this link until next release. 



## 8.1.7 (2023-08-30)

#### Fix

* Multiple qrcode. 

#### Other

* Fix tag. 



## 8.1.6 (2023-08-30)

#### New

* Add prerelease. 

#### Fix

* One click qrcode. 

* Typo. 

* Prerelease. 

* Tag version. 

#### Other

* Test. 



## 8.1.4 (2023-08-30)

#### Other

* Better downgrade. 



## 8.1.3 (2023-08-30)

#### Other

* Show short link url. 



## 8.1.2 (2023-08-30)

#### Fix

* Disable user bug. 



## 8.1.1 (2023-08-30)

#### Fix

* Bug in disabling users. 



## 8.1.0 (2023-08-30)

#### Fix

* Download issue. 

#### Other

* Disable name in configs. 



## 8.0.3 (2023-08-29)

#### Other

* Use singbox config in hiddifynext. 

* Optimize get configs. 



## 8.0.2 (2023-08-29)

#### New

* Add download directly from github. 



## 8.0.1 (2023-08-29)

#### Other

* Better error logs. 

* Better fix. 



## 8.0.0 (2023-08-29)

#### New

* Disable cache on error. 

* Add short link for ease user access. 

* Add unified link. 

* Add auto page. 

* Add full singbox config. 

* Add UDP support for SSH. 

* Force user to double check decoy site. 

* Generate ssh key if empty. 

* Reset cache on change any config. 

* Change caching method to pickle. 

* Speed up the panel. 

* Speed up the panel by using redis. 

* Add auto button. 

* Add auto sub. 

* Add report analyser. 

* Add ssh keys to the backup. 

* Add ability to change reality keys. 

* Add unsigned https ip. 

* Better singbox config. 

* Add caching for speed up some process. 

* Add singbox config. 

* Add singbox config for ssh. 

* Add ssh server port. 

* Add ssh user support. 

#### Changes

* Remove access by https://ip if there is some domains. 

* Better singbox config. 

* Handle exception for redis. 

* Disable ui download. 

* Add dns to tcp. 

* Update usage. 

* Add restart on change ssh configs. 

* Remove ssh key info. 

* Disable caching. 

#### Fix

* Better open. 

* _ in the begin of profile name. 

* Caching error. 

* Rocket Loader. 

* Bug. 

* Bug in cache. 

* Usage info and sub. 

* Bug. 

* Font issue. 

* Rounding option in v2ray configs. 

* Ssh multiple time added. 

* Linux. 

* Lang issues. 

* Delay in updating proxies. 

* Ssh ip domain bug. 

* Ssh ip. 

* Bug. 

* Bug in secure link. 

* Bug in reality when asn failed. 

* Release message bug. 

* Clash config. 

* Singbox config. 

* Bug. 

* No commit message. 

* Bug in singbox. 

* Bug. 

* Singbox config issue. 

* Add remove bug. 

* Ssh keys json. 

* Bug. 

* Ssh config. 

* Bugs. 

* Singbox api. 

* Bug in userusage. 

* Singbox comment. 

* Singbox. 

* Bool. 

* Remove client. 

* Singbox error. 

* Config issue. 

* Bug. 

* Bug. 

* Bug. 

* Typo. 

* Bug. 

* Ssh liberty redis path. 

#### Other

* Fix bug with rocket loader. 

* Fewer click in auto link. 

* Better translations. 

* Add unlimited usage. 

* Update translations. 

* Remove expire days from report if it is more than 1000 days or if usage limit is more than 100,000G. 

* Better display of user info in non hiddify apps. 

* Update link maker. 

* Translate to persian. 

* Set default stack to system. 

* Merge branch 'main' of github.com:hiddify1/HiddifyPanel. 

* Merge pull request #18 from randomguy-on-internet/main. 
  _fixing IPv6 issue for resolving IPv6's behind domain in auto cdn_

* Fixing IPv6 issue for resolving IPv6's behind domain in auto cdn. 
  _adding brackets to avoid errors when converting domains to ipv6.

aaaa:bbbb:cccc:dddd -> [aaaa:bbbb:cccc:dddd]_

* Fix; v2ray bug. 

* New; add ssh in sub link. 

* Update. 

* Update. 

* Merge branch 'main' of github.com:hiddify1/HiddifyPanel. 

* Merge pull request #17 from randomguy-on-internet/main. 
  _Reality utls bug_

* Utls bug. 
  _fixing utls bug for reality configs_

* Fix singbox ip. 

* FIX: 

* Merge branch 'main' of github.com:hiddify1/HiddifyPanel. 

* Merge pull request #14 from randomguy-on-internet/patch-1. 
  _clash GRPC bug_

* Update link_maker.py. 

* Update link_maker.py. 



## 7.2.0 (2023-08-05)

#### New

* Add  compatibility for downgrade for ssh. 



## 7.1.9 (2023-07-30)

#### Fix

* Bugs. 



## 7.1.8 (2023-07-30)

#### Other

* Update license. 

* Update license. 



## 7.1.7 (2023-07-30)

#### Other

* Update. 



## 7.1.6 (2023-07-30)

#### New

* Update to open source. 

#### Other

* Apply formating. 



## 7.1.3 (2023-06-14)

#### New

* Remove old runs. 

#### Fix

* Reset bug. 

#### Other

* Add manually. 



## 7.1.2 (2023-06-13)

#### Other

* Update translation. 



## 7.1.1 (2023-06-13)

#### Fix

* Cpu percentage. 



## 7.1.0 (2023-06-13)

#### Fix

* Setting not saved. 

* Restart. 

* Loading issues. 

#### Other

* Update. 



## 7.0.9 (2023-06-04)

#### Fix

* Domain mode. 



## 7.0.8 (2023-06-04)

#### New

* Group modes. 



## 7.0.7 (2023-06-04)

#### New

* Remove gov websites from decoy sites. 

* Add domain fronting to the domains. 

#### Fix

* Telegram section will be displayed only when the domain. 

* Revert. 



## 7.0.6 (2023-05-30)

#### Fix

* Domain. 



## 7.0.5 (2023-05-30)

#### Fix

* Backup. 

* Ping. 

* Backup domains. 



## 7.0.4 (2023-05-30)

#### Fix

* Home not loading. 



## 7.0.3 (2023-05-29)

#### New

* If some configs are removed add them. 

* Remove old access. 

#### Fix

* Removing faketls domain. 

#### Other

* Remove grpc. 

* Remove grpc. 



## 7.0.2 (2023-05-29)

#### Fix

* Exception. 



## 7.0.1 (2023-05-29)

#### Fix

* Install bugs. 



## 7.0.0 (2023-05-29)

#### New

* Update panel. 

* Now get video from youtube if fail get it from local. 

* Add rest api. 

* Update lang. 

* Disable tcp mode. 

* Add more things. 

* Add head request. 

* Add head request. 

* Add head request. 

* Update backup with the new domains. 

* Add singbox usage. 

* Add notes for domain selection and add grpc reality. 

* Update lang. 

* Gun mode for grpc. 

* Fix ip behind cdn. 

* Add singbox api. 

* Remove hiddify:// on copy. 

* Do not inverse logs. 

* Add downgrade. 

* Add core selector. 

* Show error when autocdn format has problem. 

* Add reality. 

* Add worker domain. 

* Add multi domain reality, add core selector. 

* Add pt lang. 

#### Changes

* FirstAdmin->owner. 

#### Fix

* Bug. 

* Worker bug. 

* Downgrade. 

* Quick-setup bug. 

* Sublink only links. 

* Singbox bug. 

* Subonly links. 

* Lastindexof. 

* Installation finished. 

* Bug. 

* Bug. 

* Bug. 

* Singbox only support one servername. 

* New reality issues. 

* Typo. 

* Bug. 

* Sort bug. 

#### Other

* Better display logs. 

* Add: X-Real-IP header. 

* Remove extra text in footer. 



## 6.5.4 (2023-05-09)

#### Fix

* Bug in sort by expire date. 

#### Other

* Merge branch 'main' of github.com:hiddify1/HiddifyPanel. 

* Update custom.css. 

* Update custom.css. 



## 6.5.3 (2023-05-06)

#### Other

* Better result. 



## 6.5.2 (2023-05-05)

#### New

* Add dns. 

#### Fix

* Colors and result dialog. 



## 6.5.1 (2023-05-05)

#### New

* Add color in output. 

#### Other

* Update: lang. 



## 6.5.0 (2023-05-05)

#### New

* Add mode for warp. 



## 6.4.2 (2023-05-04)

#### Changes

* Fix shadowtls. 

#### Other

* Remove shadow tls from sub link. 



## 6.4.1 (2023-05-04)

#### New

* Show notification. 



## 6.4.0 (2023-05-04)

#### New

* Add warp plus code. 

#### Fix

* Bug. 



## 6.3.0 (2023-05-04)

#### Other

* Fix translate. 

* Enable warp. 



## 6.2.1 (2023-05-04)

#### Fix

* Base64. 



## 6.2.0 (2023-05-04)

#### New

* Add button. 

* Auto redirect to quick setup if not setup. 

#### Fix

* V2rayng. 

* Bug. 



## 6.1.7 (2023-05-04)

#### New

* Add HiddifyNG google play link. 



## 6.1.6 (2023-05-04)

#### Other

* Update links. 



## 6.1.4 (2023-05-03)

#### Fix

* Persian user profile. 



## 6.1.3 (2023-05-03)

#### New

* Add fragment in url. 



## 6.1.2 (2023-05-03)

#### Other

* Temp disable fragment. 



## 6.1.1 (2023-05-03)

#### Fix

* V2rayng download link. 



## 6.1.0 (2023-05-03)

#### Other

* Add profile title. 



## 6.0.1 (2023-05-01)

#### Other

* Update lang. 



## 6.0.0 (2023-05-01)

#### New

* Add fragment. 

* Add hiddify ng. 

* Better. 

* Add hiddify. 

* Add fragment. 

* Allow cdn and relay to add as only panel domains. 

#### Fix

* Color. 

#### Other

* UPDATE LANG. 

* Fix. 

* Update lang. 

* Temporary remove auto ip display. 

* Update lang. 

* Only 10 second to propose domains. 



## 5.0.3 (2023-04-27)

#### New

* Change back ios. 



## 5.0.2 (2023-04-26)

#### Other

* Change color. 



## 5.0.1 (2023-04-26)

#### New

* Add usage in sublink. 



## 5.0.0 (2023-04-26)

#### Fix

* Domain type. 

#### Other

* Better adding domains. 



## 4.5.1 (2023-04-26)

#### Other

* Update hiddify clash. 



## 4.5.0 (2023-04-26)

#### New

* Add ipv6 in cf api. 

* Fix v2rayng. 

* Add disable button and new style. 

* Better result page. 

* Add minimum valid users. 

* Add ip limits. 

* Organize better. 

#### Fix

* Bugs. 

* Bug. 

* Reality and xtls clash. 

* Bugs in update. 

* Usage bug. 

* Bug. 

* Selection. 

* Reality. 

* Bug. 

* Update. 

* Bug. 

* Auto cdn in user links. 

* Min users. 

#### Other

* Add hiddify links. 

* Better backup. 

* Fix. 

* Fix. 

* Fix. 

* Fix import. 



## 4.3.1 (2023-04-21)

#### Fix

* Backup date. 



## 4.3.0 (2023-04-21)

#### New

* Apple Colors. 



## 4.2.9 (2023-04-21)

#### New

* Super user infinit users. 



## 4.2.8 (2023-04-21)

#### Fix

* Bug. 



## 4.2.7 (2023-04-21)

#### Fix

* Sysout. 

* Typo. 



## 4.2.6 (2023-04-21)

#### New

* Priority in sublink only link. 



## 4.2.5 (2023-04-21)

#### Fix

* User. 



## 4.2.4 (2023-04-21)

#### Fix

* Backup bug. 

* Release issue. 



## 4.2.1 (2023-04-21)

#### Fix

* Usage. 



## 4.2.0 (2023-04-21)

#### New

* Click on admin. 

* Sub admins can have limits. 



## 4.1.2 (2023-04-20)

#### Fix

* No commit message. 



## 4.1.1 (2023-04-20)

#### Fix

* Bug. 



## 4.1.0 (2023-04-20)

#### New

* Fix backup. 

* Add permission for admin. 

#### Other

* Check datetime. 



## 4.0.5 (2023-04-19)

#### New

* Update. 

#### Fix

* Usage not counted. 



## 4.0.4 (2023-04-19)

#### Fix

* Alias. 



## 4.0.3 (2023-04-19)

#### Fix

* Xtls. 



## 4.0.2 (2023-04-19)

#### Fix

* Check proxy add. 



## 4.0.1 (2023-04-19)

#### Fix

* Bug. 



## 4.0.0 (2023-04-19)

#### New

* Telegram error check. 

* Change slave to agent. 

* Verify reality configs correctness. 

* Add warning for reality. 

* Disable warning to close. 

* Add telegram messages. 

* Send message to clients. 

* Reality is comming. 

* Add reality. 

* Ask before doing actions. 

* Better domain manager. 

* Hirarchy admin. 

* Multiple admin level, seperated usage per admin, parent_panel, backup to telegram, send message to telegram. 

* Add parent panel. 

#### Fix

* 7days. 

* Flow. 

* Bug in adding special char. 

* Flow bug. 

* Reality xtls. 

* No commit message. 

* Unsupported reality. 

* Update. 

* Permission erros and coutdown in persian error. 

* Telegram bot. 

* Bug. 

* Bug. 

#### Other

* Check. 

* Test: reality domains. 

* Chack organizarion name. 

* Add user link to msg. 

* Show warning for invalid alias. 

* Test: reality. 

* Add reality. 

* Add reality tag. 

* Update lang. 

* Remove speedtest. 

* Update to 1.8.1. 

* Fix. 

* Update: translation. 

* Fix bugs. 

* Update py. 



## 3.1.19 (2023-04-17)

#### Fix

* * domain. 



## 3.1.17 (2023-04-17)

#### Fix

* Bug in new installs. 



## 3.1.16 (2023-04-17)

#### Fix

* Fix new installation bug. 



## 3.1.15 (2023-04-17)

#### New

* Fix bug. 



## 3.1.14 (2023-04-16)

#### Fix

* Bot issue. 

#### Other

* Update. 



## 3.1.13 (2023-04-15)

#### Fix

* Loading dep. 



## 3.1.12 (2023-04-15)

#### Fix

* Bug. 

* Bug. 



## 3.1.10 (2023-04-15)

#### New

* Add confirmation before actions. 



## 3.1.9 (2023-04-15)

#### Other

* Fix. 



## 3.1.6 (2023-04-11)

#### Fix

* Yesterdays online. 



## 3.1.5 (2023-04-11)

#### New

* Fix the error in restoring configs. 



## 3.1.4 (2023-04-10)

#### Fix

* Bug. 



## 3.1.3 (2023-04-10)

#### Fix

* Issue with first setup. 



## 3.1.2 (2023-04-10)

#### Changes

* Add profile-web-page-url. 

#### Fix

* Persian ips. 

* Too much print. 



## 3.1.1 (2023-04-10)

#### Other

* Update. 



## 3.1.0 (2023-04-10)

#### New

* Optimize user changes. 

* Make footer in center for small devices. 

* Add more ips from ircf. 

#### Changes

* Change today's color. 

#### Fix

* Bot issue. 



## 3.0.9 (2023-04-09)

#### Fix

* Display issue of network. 

#### Other

* Update. 



## 3.0.8 (2023-04-09)

#### Fix

* Tgbot. 

#### Other

* Register bot if not registered. 

* Registerbot if not registered. 



## 3.0.7 (2023-04-09)

#### Fix

* G. 



## 3.0.6 (2023-04-09)

#### New

* Update translations. 

#### Other

* Force register bot if not registered. 



## 3.0.5 (2023-04-09)

#### Fix

* Folder size. 

* Versioning. 

* Bot add loading animation. 



## 3.0.4 (2023-04-09)

#### Fix

* Issues. 

* Issues. 



## 3.0.3 (2023-04-09)

#### Fix

* Error in changelog. 

#### Other

* Add auto cdn ip maker. 



## 3.0.2 (2023-04-09)

#### Other

* Remove change log. 



## 3.0.0 (2023-04-09)

#### New

* Show pwa notif only in home screen. 

* Update translation, remove tuic. 

* Fix package ended. 

* Add username in the link. 

* Add identify ip from X-Forwarded-For. 

* Auto update tails. 

* Add other country. 

* Search by english keyword in persian. 

* Remove netdata add history. 

* Add auto dark mode detector. 

* New sidebar. 

* Fix fingerprint. 

* Add darkmode. 

* Add new shatel. 

* Add wingsx. 

* Better user update usage. 

#### Changes

* Better style. 

#### Fix

* No commit message. 

* Style. 

* Daily, montly and weekly. 

* Vpn window for other countries. 

* Dark mode issues. 

* Progress bar. 

* Typo. 

* Last usage. 

* Usage. 

* Style. 

* No commit message. 

* No commit message. 

* Sidebar in xs. 

* Remaing days. 

* Big int issues. 

* Daily usage. 

* No commit message. 

* Do not show countdown in status. 

* Close boxes after search. 

* Bug. 

* Issues. 

* Bug. 

* Some updates. 

* Bug. 

* Template. 

* Pwa notification. 

* Dark mode issue. 

* No commit message. 

* Reset xray on model change. 

#### Other

* Update lang. 

* Disable netdata fix new user. 

* Add disbale user, network speed and more. 

* Remove sub links when package ended, add more and more. 

* Remove disk on small screens. 

* Show 3 column in big screens. 

* Update. 

* Add hiddify. 

* Remove test. 

* Add multiple process in dashboard. 

* Fix. 

* Fix big int. 

* Not using  * in ssl domains. 

* New; add support for * domains. add search in settings,fix bugs. 

* Update. 

* Fix the problem. 

* Fix bug. 

* Reduce build time. 

* Fix release message. 

* Commit all changes. 

* Add: cloudflare api. 



## 2.9.0 (2023-03-30)

#### New

* Select random operator if not detected. select random operator if multiple item exist. 

* Add notif when outdated. 

* Add asiatech. 

* Better information and fixed ip. 

* Add window only if cdn exist. 

* Fixing asn in sub link. 

* Show timer in apply configs. 

* Add ip info in sub link. 

* Add ip debug info in speed test. 

* Add backward compatibility. 

* Show version in error page. 

* Add clean ip support. 

* Add cloudflare api. if you add cloud flare api it will create or update domains automatically. 

* Add alias support for parent domain. 

* Central panel. 

* Disallow bot and search engines to access the site. 

* Add country for specific country needs. 

* Add restart action. 

* Auto reset if needed after changing configs. 

* Update. 

* Show notif on ios. 

* Add splash. 

* Same format. 

* Add splash screen. 

* Adding panel app :) 

* Increase user page size to 50. 

* Add encryption to vmess. 

* Add tls_h2 in sublinks. 

* Add h2 protocols. 

* Add encryption for vmess for better hidding traffic in http. 

* You can now remove port 80 and 443 from the proxies. 

* Convert old domain fronting configs to fake. 

* Open bot directly in telegram. 

* Open tgbot directly in telegram. 

* Add h2 support. 

* Add ios, none, edge, random to the utls settings. 

* Do not show http if http is diabled. 

* Add ports to all configs and in clash configs. 

* Make proxynames editable. 

* Add multiple ports. 

* Support multiple ports. 

#### Changes

* Ip only for auto cdn ip. 

* Better manage db init. 

* Better manage domains. 

* Show android webapp. 

* Remove  fingerprint. 

* Update android hiddify app. 

* Remove fingerprint. 

* Add get_domain. 

* Optimise link maker. 

* Move utls config to tls config. 

#### Fix

* No commit message. 

* Mokhaberat. 

* Error prune auto cdn ip. 

* Has cdn. 

* Zitel. 

* All errors. 

* Twitter. 

* Asn bug. 

* Video playback. 

* Cleanip. 

* Bug. 

* Error in access user page in some domains. 

* Description. 

* Backward compatibility. 

* Massive sysout. 

* Not showing all proxies. 

* Clean ip bug. 

* User ip. 

* Bug. 

* Auto cdn ip proxy. 

* Bugs. 

* Bug. 

* Bug. 

* Update. 

* Bug. 

* Resolve a problem. 

* Duplicate bug  in alias. 

* Configs in bot notworking. 

* Quick setup bug. 

* Bug in first install. 

* Show apply config on new domain. 

* Quicksetup bug. 

* Db init. 

* Telegram start. 

* New telegram bot format. 

* Bugs. 

* Compile issue. 

* Release. 

* Bugs. 

* Test. 

* Do not show fake domains in user links. 

* Bug in user page in title. 

* Bug in incorrect admin link print. 

* Workflow. 

* Release bug. 

* Exception in number of days. 

* Add delay before finishing the request in applying actions. 

* Showing toast on pwa. 

* Video and toast. 

* Bug not updating users. 

* Typo. 

* Bug in db domain. 

* First setup. 

* Bug in init db. 

* Not showing home title in homepage. 

* Update translations. 

* Disable some protocols in clash. 

* Clash bugs. 

* Add port. 

* Bug in model. 

* Cipher. 

* Configs in clash. 

* Clash links. 

* Clash proxies. 

* Ptls bug. 

* Clash proxies. 

* H2 links. 

* Linkmaker. 

* Import. 

* Add vless xtls. 

* H2 not showing. 

* Show v2ray configs if enabled. 

* Db. 

* Ports. 

* Typo. 

* Alpn. 

* Bug in clash. 

* Bug in ws. 

* Domain bug. 

* Clash bug. 

* Revert using api for disconnect connect users. 

* Domain. 

* Typo. 

* Python bug. 

* Typo. 

* Not showing apply config dialog. 

* Delete h1 in transport. 

* Sublink for ios. 

* Vmess host not in link. 

#### Other

* Fix bug. 

* Add hiddify. 

* Remove dynaconf. 

* Update and remove extra libs. 

* Refactor. 

* Update. 

* Add clean ip support. 

* Disbale main workflow. 

* New. 

* Test. 

* Test release. 

* Fix compile error. 

* Check. 

* Fix big. 

* New test. 

* Fix. 

* Fix. 

* Fix. 

* Fix. 

* Test. 

* Set to python 3.10. 

* Add version. 

* Pypi to hiddify-config. 

* Update. 

* Test. 

* Fix support page. 

* Remove extra log. 

* Fix xtls alpn. 



## 1.6.8 (2023-03-09)

#### Fix

* Bug in clash config. 



## 1.6.7 (2023-03-08)

#### New

* Revert back to old clash config. 

#### Changes

* Update clash configs. 

#### Fix

* Bug in clash profiles. 



## 1.6.6 (2023-03-08)

#### Fix

* Restore backup when no start days. 



## 1.6.5 (2023-03-08)

#### New

* Add backup by cli. 

#### Changes

* Better backup file name format. 

#### Fix

* Change subscription link to trojan for better compatibility. 

* When package days is not defined. 



## 1.6.0 (2023-03-08)

#### New

* New telegram bot features. 

* Update bot features. 

#### Fix

* Telegrambot. 

#### Other

* Merge branch 'main' of github.com:hiddify/HiddifyPanel. 

* Merge pull request #9 from ehsanmqn/main. 
  _Cleaning some codes based on PEP8 and adding description to the vital classes_

* Merge branch 'main' into main. 

* Short descriptions added to the classes and functions within the user.py file. 

* Imports rearranged. 

* Useless imports removed. 

* File reorganized according to PEP8 principles for increasing code readability. 

* File reorganized according to PEP8 principles for increasing code readability. 

* Merge remote-tracking branch 'refs/remotes/origin/main' 

* File reorganized according to PEP8 principles for increasing code readability. 

* File reorganized according to PEP8 principles for increasing code readability. 



## 1.5.3 (2023-03-08)

#### Changes

* Add username to bot. 

#### Fix

* Bug in v2rayng link. 

* Bug in launching app if telegram has error. 



## 1.5.2 (2023-03-08)

#### Fix

* Bug in v2ray. 



## 1.5.1 (2023-03-08)

#### Fix

* Bug in editing page. 



## 1.5.0 (2023-03-08)

#### New

* Make proxy path to be changed. 

* Add multi remove. 

* New path format. 

* Better displaying usage in ios. 

* Change proxy_path for more security. 

* Add random path for vmess,vless,v2ray,trojan. 

#### Changes

* Change base proxy path to too advanced. 

* V2ray to ss. 

#### Fix

* Bug in import users. 

* Bug in editing users. 

* Domain not showing in the domain section. 

* Red color in user page. 

* Theme bug. 

* Vmess grpc link. 

* Usage. 

* Bug in grpc vmess. 

* Wrong user usage update. 

* Remove old user when change uuid. 

* Bug not disconnecting a user on delete. 

* Add_path. 

* More stable green cadre. 



## 1.4.2 (2023-03-07)

#### New

* Add /admin without / as correct path. 

#### Fix

* Bug in telegrambot. 



## 1.4.1 (2023-03-07)

#### Fix

* Bug in add new user. 



## 1.4.0 (2023-03-07)

#### New

* Show usage in user panel. 

#### Fix

* Add some log into bot. 

* Telegram bot. 

#### Other

* Update translation. 

* Merge pull request #7 from ehsanmqn/main. 
  _Updating the telegram bot commands_

* Merge branch 'main' into main. 

* Text updated. 

* Text updated. 

* Text updated. 

* Text updated. 

* Docs added to telegram commands. 

* Docs added to telegram commands. 

* Doc added to prepare_welcome_message. 

* Doc added to prepare_welcome_message. 

* Doc added to prepare_help_message. 

* Doc added to prepare_me_info. 

* Start command changed to hello. 

* Imports rearranged. 

* Command_me completed. 

* Command_me updated. 

* Command_start updated. 

* Command_start updated. 

* Prepare_me_info added. 

* Function name updated to command_info. 

* Function name updated to command_start. 

* Command_help added. 

* Information bot updated. 

* Information bot added. 

* Information bot added. 

* Useless imports removed. 

* Welcome message updated. 

* Welcome message updated. 

* Imports reorganized. 

* Text formatted according to PEP8. 

* Useless imports removed. 

* Useless lines removed from the update_usage_callback function. 

* Useless lines removed from the get_usage_msg function. 

* Useless lines removed from the send_welcome function. 

* File reformatted according to PEP8. 

* File reorganized. 

* File reorganized. 

* Useless commented get function removed. 

* Useless imports removed. 

* Import moved to top. 

* Import moved to top. 

* Useless comment removed. 

* File reformatted according to PEP8. 

* Imports reorganized for better code review. 

* Useless commented import removed. 

* .vscode removed from the project. 



## 1.3.0 (2023-03-07)

#### New

* Add reset user's package (usage and days) 

#### Changes

* Better displaying how to change user mode. 



## 1.2.2 (2023-03-07)

#### New

* Change the default link. 



## 1.2.1 (2023-03-07)

#### New

* New favicon. 



## 1.2.0 (2023-03-07)

#### New

* Add hour in the fakeip. 

* Add fetch date as ip in the subscription link. 

* Add v2rayng as supported link for android. 

* Hide decoy port setting :D. 

* Speedup user add or remove using renewed api. 

* Speedup xray fire user. 

* Add expire days in subscription link. 

* Add usage to subscription link. 

* Add disable to users. 

* Add telegram bot command for create multiple account. 

* Users expire time will now starts from their first connection. 

#### Changes

* Add all proxies again in the clash config. 

#### Fix

* Add space in subscription link. 

* Log in xray api. 

* Bug in xray api. 

* Bug in update usage. 

* Bug in calculating active users. 

* Bug in cli. 

* Not showing reset time. 

* Bug in date. 

* Name in clash. 

#### Other

* Fix exception in remove. 

* Add log in xray api. 

* Update xray log. 



## 1.1.2 (2023-03-05)

#### New

* New icon. 

* Change backend uwsgi. 



## 1.1.1 (2023-03-05)

#### Fix

* Bug in update when one usage used out usage. 



## 1.1.0 (2023-03-05)

#### New

* Enable tuic and shadowtls for public. 

* Enable tuic for all. 

* Add tuic !!! The fastest protocol with lowest latency. 

* Add alias for telegram. 

* Add support for shadowtls. 

* Make proxies selectable for each domain. 

* Show selectable proxies first. 

* Remove all proxies. 

* Better organization of proxies in clash. 

* Add a profile for each domain in clash configs. 

* Show apply config on changing domain only when needed. 

* Add description for adding alias. 

* Add custom name for domain (alias) 

* Allow users to select proxies from only one domain in clash. 

* Add sequential, loadbalance and auto as an option to select specific domain in clash. 

* Add load balance in clash rules. 

* Telegram bot, We need contributors in this part. 

* Add simple telegram bot. 

#### Changes

* Add demo bot request. 

* Improve translations. 

#### Fix

* Tuic will not shown in normal clash. 

* Change tuic params. 

* Bug in clash config for tuic. 

* Clash config with tuic. 

* Showing tuic only for direct domains. 

* Tuic in proxies. 

* Bug in clash profile. 

* Not displaying green box in update. 

* Db version. 

* Add consistency in changing dbversion. 

* Bug in enabling tuic and shadowtls. 

* Telegram link bug. 

* Hide release commits. 

* Alias name in clash config. 

* Bug in showing a specific domain. 

* Bug in clash config. 

* Bug in usage reset time. 

* Bug in showing last day. 

#### Other

* Fix cert error in tuic. 

* Change release log format. 



## 1.0.0 (2023-02-28)

#### New

* Add default parent domain. 

#### Fix

* Show success message only on end. 

#### Other

* Add utls to be configured. 

* Show domain change window after quick setup. 



## 0.9.111 (2023-02-28)

#### Other

* Add dev branch. 



## 0.9.110 (2023-02-28)

#### Fix

* Restore error. 



## 0.9.109 (2023-02-28)

#### Fix

* Adding unique id for old installations. 



## 0.9.108 (2023-02-28)

#### Fix

* Bug in quick setup. 

* Bug in quick setup. 



## 0.9.107 (2023-02-28)

#### Fix

* Bug in restore domain. 



## 0.9.106 (2023-02-28)

#### Fix

* Bug in child. 



## 0.9.105 (2023-02-28)

#### Fix

* Bug in child_ip. 



## 0.9.104 (2023-02-28)

#### Fix

* Bug in admin layout. 



## 0.9.103 (2023-02-28)

#### New

* Add actions in parent. 



## 0.9.102 (2023-02-28)

#### Fix

* Bug in setting child. 



## 0.9.101 (2023-02-28)

#### New

* Add api. 



## 0.9.100 (2023-02-28)

#### Other

* Change default fingerprint to andorid. 



## 0.9.99 (2023-02-28)

#### New

* Add telegram_bot_token. 

* Better verify domain. 



## 0.9.98 (2023-02-27)

#### Fix

* Relase message bug. 

* Bug in release message. 

* Version error. 

#### Other

* Update. 

* Update. 



## 0.9.96 (2023-02-27)

#### Other

* Update relative date to days if less than 2 months. 



## 0.9.95 (2023-02-27)

#### Fix

* Bug in user panel. 

#### Other

* Update. 



## 0.9.94 (2023-02-27)

#### Other

* Update. 

* Update stash and shadowlink. 



## 0.9.93 (2023-02-27)

#### Other

* Fix bug when user max usage is zero. 

* Add parent_domains to cli. 



## 0.9.92 (2023-02-27)

#### Other

* Fix expirydate issue. 



## 0.9.91 (2023-02-26)

#### Other

* Fix bool config. 



## 0.9.90 (2023-02-26)

#### Other

* Fix last online. 



## 0.9.89 (2023-02-26)

#### Other

* Fix. 

* Fix bug. 



## 0.9.88 (2023-02-26)

#### Other

* Add pyyaml. 



## 0.9.87 (2023-02-26)

#### Other

* Remove update db notif. 



## 0.9.86 (2023-02-26)

#### Other

* Fix auto update usage. 

* Update db on init. 



## 0.9.85 (2023-02-26)

#### Other

* Fix update usage. 



## 0.9.84 (2023-02-26)

#### Other

* Fix null bug. 



## 0.9.83 (2023-02-26)

#### Other

* Update. 

* Add chart for online user. 

* Add online users. 



## 0.9.82 (2023-02-26)

#### Other

* Fix bad bug. 



## 0.9.81 (2023-02-26)

#### Other

* Add tun mode in clash proxies. 

* Not exist domain. 



## 0.9.80 (2023-02-26)

#### Other

* Update. 

* Fix bug in import users. 

* Update centeral panel layoutt. 



## 0.9.79 (2023-02-26)

#### Other

* Fix. 



## 0.9.78 (2023-02-26)

#### Other

* Fix. 

* Update. 



## 0.9.77 (2023-02-26)

#### Other

* Update. 



## 0.9.76 (2023-02-26)

#### Other

* Fix change lang issue. 



## 0.9.75 (2023-02-26)

#### Other

* Fix backup. 

* Update. 



## 0.9.74 (2023-02-26)

#### Other

* Fix. 

* Update. 



## 0.9.73 (2023-02-26)

#### Other

* Fix. 



## 0.9.72 (2023-02-26)

#### Other

* Fix. 



## 0.9.71 (2023-02-26)

#### Other

* Fix update panel. 



## 0.9.70 (2023-02-26)

#### Other

* Update. 

* Update. 

* Fix updateusage. 

* Fix. 

* Update panel. 

* Fix. 

* Fix child. 

* Fix db. 

* Add config cli. 

* Fix. 

* Fix domains. 

* Update. 

* Updaet. 

* Add unique id. 

* Update. 

* Update. 

* Update. 

* Update. 

* Add json. 

* Update. 

* Fix. 

* Update. 

* Update. 

* Add set config from cli. 

* Fix all configs. 

* Add parent panel. 



## 0.9.66 (2023-02-25)

#### Other

* Fix multi link. 

* Merge branch 'main' of github.com:hiddify/HiddifyPanel. 

* Update README.md. 



## 0.9.65 (2023-02-24)

#### Other

* Fix restore and backup of domains. 



## 0.9.64 (2023-02-23)

#### Other

* Fix backup. 



## 0.9.63 (2023-02-23)

#### Other

* Fix backup. 



## 0.9.62 (2023-02-22)

#### Other

* Fix loop. 



## 0.9.61 (2023-02-22)

#### Other

* Fix. 



## 0.9.60 (2023-02-22)

#### Other

* Add hiddify desktop. 

* Add ability to change proxy path. 

* Add restore settings enable disable. 

* Add more info about relay and fake. 



## 0.9.59 (2023-02-22)

#### Other

* Update. 

* Update. 

* Update. 



## 0.9.58 (2023-02-22)

#### Other

* Add autopep8. 

* Adding domain specific configuration. 

* Add reset after 30 days. 

* Add version to home. 



## 0.9.57 (2023-02-17)

#### Other

* FIX. 

* Change  admin secret to lower case. 

* Update ios. 



## 0.9.56 (2023-02-16)

#### Other

* Add ios. 



## 0.9.55 (2023-02-16)

#### Other

* Fix stash link in ios. 



## 0.9.54 (2023-02-16)

#### Other

* Fix support box in mobile. 



## 0.9.53 (2023-02-16)

#### Other

* Add version in menu. 



## 0.9.52 (2023-02-16)

#### Other

* Add version to sidebar. 



## 0.9.51 (2023-02-16)

#### Other

* Fix layout. 



## 0.9.50 (2023-02-16)

#### Other

* Update. 

* Notify domain change on backup. 



## 0.9.49 (2023-02-16)

#### Other

* Update. 



## 0.9.47 (2023-02-16)

#### Other

* Fix click. 



## 0.9.46 (2023-02-16)

#### Other

* Fix error. 



## 0.9.45 (2023-02-16)

#### Other

* Update. 

* Fix not showing date in firefox. 



## 0.9.44 (2023-02-16)

#### Other

* Update. 

* Fix error in change proxy apply. 



## 0.9.43 (2023-02-16)

#### Other

* Remove some dependencies. 



## 0.9.42 (2023-02-16)

#### Other

* Update. 



## 0.9.41 (2023-02-16)

#### Other

* Update. 



## 0.9.40 (2023-02-15)

#### Other

* Fix exception. 



## 0.9.39 (2023-02-15)

#### Other

* Add domain name to clash proxy. 

* Allow ipv6. 

* Update. 

* Fix invalid domain names for decoy website. 



## 0.9.38 (2023-02-15)

#### Other

* Add hiddify proxy v0.11. 



## 0.9.37 (2023-02-15)

#### Other

* Update. 

* Update. 



## 0.9.35 (2023-02-15)

#### Other

* Add version. 

* Add version in panel. 



## 0.9.33 (2023-02-15)

#### Other

* Add hiddify android v 0.10. 

* Add global client fingerprint. 

* Fix ipv6. 



## 0.9.31 (2023-02-15)

#### Other

* Fix full install everytime. 



## 0.9.30 (2023-02-15)

#### Other

* Fix represntation of fake in user page. 



## 0.9.29 (2023-02-15)

#### Other

* Add fake domain. 



## 0.9.28 (2023-02-15)

#### Other

* Add fake domain. 



## 0.9.27 (2023-02-15)

#### Other

* Update. 



## 0.9.26 (2023-02-14)

#### Other

* Update. 



## 0.9.25 (2023-02-14)

#### Other

* Update. 



## 0.9.22 (2023-02-14)

#### Other

* Fix. 



## 0.9.21 (2023-02-14)

#### Other

* Remove direct links in CDN. 



## 0.9.20 (2023-02-14)

#### Other

* Fix direct domain db. 



## 0.9.19 (2023-02-14)

#### Other

* Add ipv6 connections. 



## 0.9.18 (2023-02-14)

#### Other

* Update multi domain. 



## 0.9.17 (2023-02-14)

#### Other

* Update. 



## 0.9.15 (2023-02-14)

#### Other

* Add multi link. 



## 0.9.14 (2023-02-14)

#### Other

* Update. 



## 0.9.13 (2023-02-14)

#### Other

* Fix. 



## 0.9.12 (2023-02-13)

#### Other

* Add fingerprint in share link. 



## 0.9.11 (2023-02-13)

#### Other

* Remove need for apply for adding a user. 

* Update. 



## 0.9.10 (2023-02-10)

#### Other

* Add grpc direct. 

* Add relay mode. 



## 0.9.9 (2023-02-09)

#### Other

* Update quick setup. 

* Update. 

* Update. 



## 0.9.8 (2023-02-09)

#### Other

* Update. 



## 0.9.7 (2023-02-09)

#### Other

* Fix translation. 



## 0.9.6 (2023-02-09)

#### Other

* Add specified ip for cdn hosts. 

* Add forced ip. 



## 0.9.5 (2023-02-09)

#### Other

* Remove. 



## 0.9.4 (2023-02-09)

#### Other

* Update. 



## 0.9.3 (2023-02-09)

#### Other

* Update. 

* Add fingerprint. 

* Add fingerprint. 



## 0.9.2 (2023-02-09)

#### Other

* Fix xtls vision. 

* Remove trojan and add vless. 

* Remove xtls direct. 



## 0.9.1 (2023-02-09)

#### Other

* Fix layout. 

* Update. 

* Update link. 

* Update. 

* Update. 

* Update. 

* Update. 

* Update. 

* Add link from domain to admin page. 

* Update ui. 

* Ram update. 

* Update. 

* Update. 

* Update. 

* Update. 

* Update. 

* Update. 

* Update. 

* Update. 

* Update ux and ui in admin. 

* Update. 

* Fix emergency access. 

* Fix. 

* Organizing db. 

* Fix error csrf. 

* Fix. 

* Update. 

* Remove verification. 

* Fix setting admin. 

* Fix. 

* Update. 

* Update. 

* Fix caps domain. 

* Fix v2ray. 

* Remove csrf. 

* Fix not creating same uuid in restore. 

* Fix alpn. 

* Remove alpn for h2 in links. 

* Fix faketls. 

* Update. 

* Update. 

* Update. 

* Update link_maker.py. 

* Update link_maker.py. 

* Update. 

* Fix. 

* Update icon. 

* Update usage. 

* Add domain to infoname. 

* Fix bug. 

* Fix domain fronting. 

* Showing alert before leaving apply settings page. 

* Update. 

* Lang update. 

* Update. 

* Fix. 

* Fix. 

* Fix fake. 

* Update. 

* Fix bug. 

* Add temporary link. 

* Fix bug. 

* Fix. 

* Update. 

* Update. 

* Add an option to select between monthly and total. 

* Update translation. 

* Add some configs. 

* Update. 

* Update. 

* Update translation. 

* Add backup and restore. 

* Fix support link. 

* Fix admin link. 

* Update. 

* Fix bug in domain. 

* Update. 

* Fix ip removed. 

* Update lang. 

* Validate domain. 

* Fix domian. 

* Add user error message. 

* Fix bug. 

* Update. 

* Fix. 

* Add first setup. 

* Fix init bug. 

* Update. 

* Update. 



## 0.9.0 (2023-02-04)

#### Other

* Update translations. 

* Update. 

* Add donation link. 

* Add apply config for users. 

* Update. 

* Add branding link. 

* Update. 

* Update ui. 

* Full. 

* Update. 

* Add full install option. 

* Update. 

* Update. 

* Update telegram lib. 

* Quicksetup lang. 

* Add admin language. 

* Update. 

* Update admin lang. 

* Fix delete user error. 

* Fix. 

* Update. 

* Fix update db version. 

* Update db. 

* Add log for initdb. 

* Update. 

* Fixed. 

* Fix user. 

* Update translations. 

* Update. 

* Charts info. 

* Update. 

* Update. 

* Add telegram lib. 

* Fix float. 

* Fix sqlalchemy. 

* Update. 

* Remove some logs. 

* Update. 

* Add temporary rule for firewall to access. 

* Random port. 

* Fix not reset the usage. 

* Add icon, add temp port update message. 

* Update remove incomplete configs. 

* Small fix. 

* Fix user remove error and more checkings. 

* Fix link. 

* Fix link. 

* Add api. 

* Fix usage shown. 

* Update. 

* Add log finish message. 

* Add default user link info message for quick setup. 



## 0.8.6 (2023-02-03)

#### Other

* Update. 



## 0.8.5 (2023-02-03)

#### Other

* Fix grpc link. 

* Fix normal clash link. 

* Fix bug in versioning. 



## 0.8.4 (2023-02-03)

#### Other

* Fix bugs. 



## 0.8.3 (2023-02-03)

#### Other

* Fix uuid. 



## 0.8.2 (2023-02-03)

#### Other

* Fix vmess links. 

* Fix grpc. 

* Fix ios links. 

* Fix bug in telegram and not showing all emails. 



## 0.8.1 (2023-02-02)

#### Other

* Fix bug in time. 



## 0.8.0 (2023-02-02)

#### Other

* Update. 

* Update. 

* Update. 

* Update ui. 

* Update style. 

* Update style. 

* Update. 

* Update http-opts. 

* Fix. 

* Update link maker. 

* Fix port bug. 

* Update. 

* Fix bug. 

* Remove vless and xtls and shadowtls for normal clash. 



## 0.7.0 (2023-02-02)

#### Other

* Update. 

* Update clashlinks. 

* Fix update usage. 



## 0.6.0 (2023-02-02)

#### Other

* Update. 

* New translations. 

* Fix. 

* Fix bug. 



## 0.5.0 (2023-02-02)

#### Other

* Update translation. 

* Add auto update translations. 

* Fix import. 

* Add mo files. 

* Trying to fix translation issues. 

* Update translations. 

* Update. 

* Add translations. 

* Update. 

* Add link. 

* Add chinese lang. 

* Add auto translate. 

* Fix. 

* Fix translations. 

* Remove changing proxy path. 

* Add success notification to domain. 

* Remove category from config. 

* Update. 

* Update. 

* Fix decoy site to domain. 

* Update order. 

* Update. 

* Reorgnizing. 

* Fix cli bug. 

* Update. 

* Update. 



## 0.4.0 (2023-02-01)

#### Other

* Update FUNDING.yml. 

* Update. 

* Add selectable proxies. 

* Selectable proxy. 

* Update. 

* Latest update. 

* Update. 

* Adding tuic, shadowtls, ssr, ui improvment. 

* Update user ui. 

* Update. 



## 0.3.0 (2023-01-22)

#### Other

* Include static files. 

* Update cli. 

* Fix prob. 



## 0.0.2 (2023-01-22)

#### Other

* Update. 

* Update. 

* Update and reset automatically the usage. 



## 0.0.1 (2023-01-21)

#### Other

* Remove windows and mac. 

* Update. 

* Add update storage. 

* First working version. 

* Create default db. 

* Update to bootstrap 5. 

* ✅ Ready to clone and code. 

* Initial commit. 
