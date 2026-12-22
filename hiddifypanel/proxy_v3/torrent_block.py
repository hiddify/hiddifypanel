"""Settings > General: Block BitTorrent. The hosts a torrent client uses to find peers: public trackers and the DHT
bootstrap routers. Blocked by name in both cores (routing and DNS) next to the bittorrent protocol rule, so the
server never joins a swarm, even when the client encrypts its peer connections.

Only hosts that do nothing but BitTorrent: whole domains (``suffixes``) only where the domain exists for a tracker
alone, otherwise the exact host name (``hosts``), so no web site is ever blocked with them.
"""

from __future__ import annotations

# DHT bootstrap routers: a client with no saved DHT nodes starts here.
_DHT_ROUTERS = (
    "router.bittorrent.com",
    "router.utorrent.com",
    "router.bitcomet.com",
    "dht.transmissionbt.com",
    "dht.libtorrent.org",
    "dht.aelitis.com",
    "router.silotis.us",
)

# Public trackers (the most used ones of the public tracker lists), by exact host name.
_TRACKER_HOSTS = (
    "tracker.torrent.eu.org",
    "open.stealth.si",
    "exodus.desync.com",
    "tracker.explodie.org",
    "tracker.tiny-vps.com",
    "open.demonii.com",
    "tracker.dler.org",
    "tracker.moeking.me",
    "tracker1.bt.moack.co.kr",
    "tracker.cyberia.is",
    "open.tracker.cl",
    "tracker.theoks.net",
    "tracker.bittor.pw",
    "tracker.internetwarriors.net",
    "tracker.pirateparty.gr",
    "tracker.zer0day.to",
    "tracker.istole.it",
    "tracker.files.fm",
    "nyaa.tracker.wf",
    "t.nyaatracker.com",
    "bt1.archive.org",
    "bt2.archive.org",
)

# Domains that exist only for a tracker: the domain and all its subdomains.
_TRACKER_SUFFIXES = (
    "opentrackr.org",
    "openbittorrent.com",
    "publicbt.com",
    "coppersurfer.tk",
    "leechers-paradise.org",
)


class TorrentBlockVar:
    """The torrent hosts for the server templates (``ctx.torrent_block``)."""

    hosts = list(_DHT_ROUTERS + _TRACKER_HOSTS)
    suffixes = list(_TRACKER_SUFFIXES)
    #: xray domain rules (routing ``domain``)
    xray_domains = [f"full:{h}" for h in hosts] + [f"domain:{s}" for s in suffixes]
    #: xray DNS ``hosts``: "#3" answers NXDOMAIN
    xray_dns_hosts = dict.fromkeys(xray_domains, "#3")


TORRENT_BLOCK = TorrentBlockVar()
