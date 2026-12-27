"""Computing and text: IPv4/IPv6 subnets, character codes (ASCII, Unicode, UTF-8), Base64, hashes and checksums, Unix
time, transfer times, URL encoding; text tools (letters, words, reversal, palindromes, anagrams, Levenshtein distance,
Morse code, letter frequencies, Soundex, case); colours (HEX, RGB, HSL, HSV, CMYK, WCAG contrast, harmonies, mixing)."""

from __future__ import annotations

import math
import re
import unicodedata

from ..i18n import T, pick
from ..parsing import ParseError, strip_accents
from .common import colon, item, note, sci

_Q = "«»\"'“”‘’`"
_SP = "\\ "          # LaTeX space between numbers
_CSP = ",\\ "


def _payload(s):
    """The text a tool works on: quotes and « le mot », "the word"… removed."""
    s = s.strip().rstrip(" ?")
    s = re.sub(r"^(?:(?:le|du|au)\s+(?:mot|texte|nom)|(?:la|de\s+la)\s+(?:phrase|cha[iî]ne(?:\s+de\s+caract[eè]res)?)|"
               r"(?:the\s+)?(?:word|string|text|phrase|name))\s+", "", s, flags=re.I)
    s = s.strip()
    if len(s) >= 2 and s[0] in _Q and s[-1] in _Q:
        s = s[1:-1].strip()
    return s


def _tt(s):
    """Text for \\texttt{} / \\text{}: LaTeX specials escaped."""
    out = []
    for c in s:
        if c in "#$%&_{}":
            out.append("\\" + c)
        elif c == "\\":
            out.append(r"\textbackslash{}")
        elif c == "~":
            out.append(r"\textasciitilde{}")
        elif c == "^":
            out.append(r"\textasciicircum{}")
        elif c == " ":
            out.append(r"\ ")
        else:
            out.append(c)
    return "".join(out)


def _code(s):
    return r"\texttt{" + _tt(s) + "}"


def _quoted(s):
    return pick(f"« {s} »", f"“{s}”")


def _qt(s):
    """A quoted payload in LaTeX prose: \\text{« … »}, which app.js may break between words."""
    esc = "".join("\\" + c if c in "#$%&_{}" else r"\textasciitilde{}" if c == "~" else r"\textasciicircum{}" if c == "^"
                  else r"\textbackslash{}" if c == "\\" else c for c in s)
    return r"\text{" + pick("« ", "“") + esc + pick(" »", "”") + "}"


def _split_bits(b):
    """A dotted 32-bit string on two lines (narrow screens)."""
    cut = b.index(".", b.index(".") + 1) + 1 if b.count(".") >= 2 else len(b) // 2
    return b[:cut], b[cut:]


def _lab(a):
    return a.replace("%", r"\%").replace("#", r"\#").replace("&", r"\&")


def _rows(pairs):
    """A two-column table: (label, LaTeX value)."""
    return r"\begin{array}{l|l}" + r" \\ ".join(rf"\text{{{_lab(a)}}} & {b}" for a, b in pairs) + r"\end{array}"


def _rows_narrow(pairs):
    return r"\begin{array}{l}" + r" \\ ".join(rf"\text{{{_lab(a)}}} \\ \quad {b}" for a, b in pairs) + r"\end{array}"


def _table_item(pairs, text_pairs, caption=None):
    it = item(latex=_rows(pairs), text=pick(" ; ", "; ").join(f"{a}{colon()}{b}" for a, b in text_pairs), caption=caption)
    it["narrow"] = _rows_narrow(pairs)
    return it


# ================================================================== IP subnets

_IPV4 = r"(\d{1,3}(?:\.\d{1,3}){3})"
_NET_CUE = (r"sous[- ]?r[eé]seau|subnet|r[eé]seau|network|adresse|address|diffusion|broadcast|masque|mask|netmask|h[oô]tes?|hosts?|"
            r"cidr|plage|range|\bip\b|ipv4|wildcard|pr[eé]fixe|prefix")


def _dotted_bits(n, plen=None):
    b = f"{n:032b}"
    octets = ".".join(b[i:i + 8] for i in range(0, 32, 8))
    if plen is None or plen in (0, 32):
        return octets
    cut = plen + plen // 8 - (1 if plen % 8 == 0 else 0)
    return octets[:cut] + "|" + octets[cut:].lstrip(".") if plen % 8 == 0 else octets[:cut] + "|" + octets[cut:]


def _bits_tex(b):
    return r"\texttt{" + b.replace("|", r"}|\texttt{") + "}"


def _ip_kind(ip):
    import ipaddress
    a = ipaddress.ip_address(ip)
    if a.is_loopback:
        return T("adresse de bouclage (loopback, 127.0.0.0/8)")
    if a.is_link_local:
        return T("adresse locale au lien (169.254.0.0/16)")
    if a.version == 4 and a in ipaddress.ip_network("100.64.0.0/10"):
        return T("espace partagé du CGNAT (100.64.0.0/10, RFC 6598)")
    if a.is_private:
        return T("adresse privée (RFC 1918 : 10.0.0.0/8, 172.16.0.0/12, 192.168.0.0/16)") if a.version == 4 else T("adresse privée")
    if a.is_multicast:
        return T("adresse de multidiffusion (multicast)")
    if a.is_reserved:
        return T("adresse réservée")
    return T("adresse publique")


def _ipv4_class(first):
    for c, hi in (("A", 127), ("B", 191), ("C", 223), ("D", 239), ("E", 255)):
        if first <= hi:
            return c


def _check_ipv4(ip):
    if any(int(o) > 255 for o in ip.split(".")):
        raise ParseError(T("Adresse IPv4 invalide : « %(ip)s » (chaque octet va de 0 à 255).", ip=ip))


def _subnet(q, low, res):
    m = re.search(_IPV4 + r"\s*/\s*(\d{1,2})(?![\d.])", q)
    dotted = re.search(_IPV4 + r"\s+(?:(?:avec\s+(?:le\s+)?)?(?:masque|mask|netmask)\s+)?(255\.\d{1,3}\.\d{1,3}\.\d{1,3})\b", q)
    if m or dotted:
        if not (re.search(_NET_CUE, low) or re.fullmatch(r"\s*" + _IPV4 + r"\s*/\s*\d{1,2}\s*", q)):
            return False
        ip = (m or dotted).group(1)
        _check_ipv4(ip)
        if m:
            plen = int(m.group(2))
            if plen > 32:
                raise ParseError(T("Préfixe invalide : /%(p)s (de /0 à /32 en IPv4).", p=plen))
        else:
            _check_ipv4(dotted.group(2))
            plen = _mask_prefix(dotted.group(2))
        return _ipv4_report(res, ip, plen, low)
    # a prefix or a mask alone: « masque de sous-réseau d'un /27 », "how many hosts in a /22", « 255.255.255.192 en CIDR »
    mp = re.search(r"(?:^|[\s(])/\s*(\d{1,2})(?![\d.])", q)
    mm = re.search(r"\b(255\.\d{1,3}\.\d{1,3}\.\d{1,3})\b", q)
    if (mp or mm) and re.search(r"masque|mask|h[oô]tes?|hosts?|adresses|addresses|sous[- ]?r[eé]seau|subnet|cidr|r[eé]seau|network|"
                                r"pr[eé]fixe|prefix|wildcard", low):
        if mp:
            plen = int(mp.group(1))
            if plen > 32:
                raise ParseError(T("Préfixe invalide : /%(p)s (de /0 à /32 en IPv4).", p=plen))
        else:
            _check_ipv4(mm.group(1))
            plen = _mask_prefix(mm.group(1))
        return _prefix_report(res, plen, low)
    return False


def _ip_in_net(q, low, res):
    """« 192.168.1.130 appartient-il à 192.168.1.128/25 », "is 10.0.5.3 in 10.0.0.0/16", "does 10.0.0.0/8 contain 10.1.2.3"."""
    net = _IPV4 + r"\s*/\s*(\d{1,2})(?![\d.])"
    m = re.search(_IPV4 + r"\s+(?:est-?(?:il|elle)?\s+)?(?:appartient(?:-il|-elle)?\s+(?:au\s+r[eé]seau\s+|au\s+sous-r[eé]seau\s+)?[aà]|"
                  r"(?:est\s+)?(?:dans|inclus[e]?\s+dans|fait(?:-il)?\s+partie\s+(?:de|du)(?:\s+r[eé]seau)?)|(?:is\s+)?(?:in|inside|within|part\s+of)|"
                  r"belongs?\s+to)\s+(?:le\s+r[eé]seau\s+|the\s+(?:network|subnet)\s+|r[eé]seau\s+)?" + net, low)
    swap = False
    if not m:
        m = re.search(net + r"\s+(?:contient(?:-il)?|inclut(?:-il)?|contains?|includes?)\s+(?:l'adresse\s+|the\s+address\s+)?" + _IPV4, low)
        swap = True
    if not m:
        return False
    if swap:
        base, plen, ip = m.group(1), int(m.group(2)), m.group(3)
    else:
        ip, base, plen = m.group(1), m.group(2), int(m.group(3))
    _check_ipv4(ip)
    _check_ipv4(base)
    if plen > 32:
        raise ParseError(T("Préfixe invalide : /%(p)s (de /0 à /32 en IPv4).", p=plen))
    to_int = lambda a: int.from_bytes(bytes(int(o) for o in a.split(".")), "big")
    to_ip = lambda n: ".".join(str(b) for b in n.to_bytes(4, "big"))
    mask = (0xFFFFFFFF << (32 - plen)) & 0xFFFFFFFF
    n_ip, n_base = to_int(ip), to_int(base)
    network = n_base & mask
    inside = (n_ip & mask) == network
    first, last = network, network | (~mask & 0xFFFFFFFF)
    res.interpretation(rf"\texttt{{{ip}}} \in \texttt{{{base}/{plen}}}\ ?", f"{ip} ∈ {base}/{plen} ?")
    verdict = T("oui") if inside else T("non")
    res.add(T("Appartenance"), item(latex=rf"\text{{{verdict}}}", text=verdict,
                                    caption=T("%(ip)s est dans %(net)s", ip=ip, net=f"{to_ip(network)}/{plen}") if inside else
                                    T("%(ip)s n'est pas dans %(net)s", ip=ip, net=f"{to_ip(network)}/{plen}")), primary=True)
    calc = item(latex=rf"\texttt{{{ip}}}\ \&\ \texttt{{{to_ip(mask)}}} = \texttt{{{to_ip(n_ip & mask)}}}",
                text=f"{ip} & {to_ip(mask)} = {to_ip(n_ip & mask)}", caption=T("adresse ET masque : le réseau de l'adresse"))
    calc["narrow"] = (r"\begin{array}{r}" + rf"\texttt{{{ip}}} \\ \&\ \texttt{{{to_ip(mask)}}} \\ \hline \texttt{{{to_ip(n_ip & mask)}}}"
                      + r"\end{array}")
    res.add(T("Calcul"), [calc,
                          item(latex=rf"\texttt{{{to_ip(network)}}}", text=to_ip(network), caption=T("réseau de %(n)s", n=f"{base}/{plen}"))])
    res.add(T("Plage du réseau"), item(latex=rf"\texttt{{{to_ip(first)}}} \to \texttt{{{to_ip(last)}}}", text=f"{to_ip(first)} → {to_ip(last)}",
                                       caption=T("%(n)s adresses", n=2 ** (32 - plen))))
    if network != n_base:
        res.add(T("Remarque"), note(T("%(b)s n'est pas l'adresse du réseau : avec /%(p)s, le réseau commence à %(n)s.", b=base, p=plen, n=to_ip(network))))
    return True


def _mask_prefix(mask):
    n = int.from_bytes(bytes(int(o) for o in mask.split(".")), "big")
    b = f"{n:032b}"
    if "01" in b:
        raise ParseError(T("Masque invalide : « %(m)s » (les bits à 1 doivent être contigus à gauche).", m=mask))
    return b.count("1")


def _hosts(plen):
    total = 2 ** (32 - plen)
    return total, (total - 2 if plen <= 30 else total)


def _hosts_note(plen):
    if plen == 31:
        return note(T("Un /31 n'a ni adresse réseau ni diffusion : ses 2 adresses servent aux liaisons point à point (RFC 3021)."))
    if plen == 32:
        return note(T("Un /32 désigne une seule machine (route d'hôte)."))
    return None


def _ipv4_report(res, ip, plen, low):
    import ipaddress
    net = ipaddress.ip_network(f"{ip}/{plen}", strict=False)
    addr = int(ipaddress.ip_address(ip))
    total, usable = _hosts(plen)
    first = net.network_address + (1 if plen <= 30 else 0)
    last = net.broadcast_address - (1 if plen <= 30 else 0)
    res.interpretation(rf"\texttt{{{ip}/{plen}}}", f"{ip}/{plen}")
    wants = ("broadcast" if re.search(r"diffusion|broadcast", low) else "mask" if re.search(r"masque|mask|netmask|wildcard", low)
             else "hosts" if re.search(r"h[oô]tes?|hosts?|combien\s+d'adresses|how\s+many\s+addresses|nombre\s+d'adresses", low)
             else "range" if re.search(r"plage|range|premi[eè]re|derni[eè]re|first|last", low) else "network")
    main = {
        "network": (T("Adresse réseau"), rf"\texttt{{{net.network_address}/{plen}}}", f"{net.network_address}/{plen}"),
        "broadcast": (T("Adresse de diffusion"), rf"\texttt{{{net.broadcast_address}}}", str(net.broadcast_address)),
        "mask": (T("Masque de sous-réseau"), rf"\texttt{{{net.netmask}}}", str(net.netmask)),
        "hosts": (T("Hôtes utilisables"), str(usable), str(usable)),
        "range": (T("Plage d'hôtes"), rf"\texttt{{{first}}} \text{{ – }} \texttt{{{last}}}", f"{first} – {last}"),
    }[wants]
    res.add(main[0], item(latex=main[1], text=main[2]), primary=True)
    pairs = [(T("adresse réseau"), rf"\texttt{{{net.network_address}/{plen}}}"),
             (T("masque"), rf"\texttt{{{net.netmask}}}"),
             (T("masque inverse (wildcard)"), rf"\texttt{{{net.hostmask}}}"),
             (T("adresse de diffusion"), rf"\texttt{{{net.broadcast_address}}}" if plen <= 30 else r"\text{—}"),
             (T("première adresse d'hôte"), rf"\texttt{{{first}}}"),
             (T("dernière adresse d'hôte"), rf"\texttt{{{last}}}"),
             (T("nombre d'adresses"), rf"2^{{{32 - plen}}} = {total}"),
             (T("hôtes utilisables"), rf"2^{{{32 - plen}}} - 2 = {usable}" if plen <= 30 else str(usable))]
    tpairs = [(a, re.sub(r"\\texttt\{([^}]*)\}|\\text\{([^}]*)\}", lambda t: t.group(1) or t.group(2), b).replace("^{", "^").replace("}", "")
               .replace(" - ", " − ")) for a, b in pairs]
    res.add(T("Sous-réseau"), [_table_item(pairs, tpairs)] + [x for x in [_hosts_note(plen)] if x])
    rows = [(T("adresse"), _dotted_bits(addr, plen)), (T("masque"), _dotted_bits(int(net.netmask), plen)),
            (T("réseau"), _dotted_bits(int(net.network_address), plen)), (T("diffusion"), _dotted_bits(int(net.broadcast_address), plen))]
    bits = item(latex=r"\begin{array}{l|l}" + r" \\ ".join(rf"\text{{{a}}} & {_bits_tex(b)}" for a, b in rows)
                + r"\end{array}", text=pick(" ; ", "; ").join(f"{a}{colon()}{b}" for a, b in rows),
                caption=T("en binaire : la barre sépare les %(n)s bits du réseau des %(h)s bits d'hôte", n=plen, h=32 - plen))
    bits["narrow"] = (r"\begin{array}{l}" + r" \\ ".join(rf"\text{{{a}}} \\ \quad {_bits_tex(_split_bits(b)[0])} \\ \quad {_bits_tex(_split_bits(b)[1])}"
                                                           for a, b in rows) + r"\end{array}")
    res.add(T("En binaire"), [bits, note(T("Adresse réseau = adresse ET masque ; diffusion = réseau OU masque inverse ; "
                                            "hôtes utilisables = 2^(32 − n) − 2 (sans le réseau ni la diffusion)."))])
    first_octet = int(ip.split(".")[0])
    res.add(T("Type d'adresse"), [note(_ip_kind(ip)),
                                  note(T("Classe historique %(c)s (avant CIDR).", c=_ipv4_class(first_octet)))])
    return True


def _prefix_report(res, plen, low):
    import ipaddress
    net = ipaddress.ip_network(f"0.0.0.0/{plen}")
    total, usable = _hosts(plen)
    res.interpretation(rf"\texttt{{/{plen}}}", f"/{plen}")
    if re.search(r"h[oô]tes?|hosts?|adresses|addresses", low):
        res.add(T("Hôtes utilisables"), item(latex=(rf"2^{{{32 - plen}}} - 2 = {usable}" if plen <= 30 else str(usable)),
                                             text=(f"2^{32 - plen} − 2 = {usable}" if plen <= 30 else str(usable))), primary=True)
        res.add(T("Masque de sous-réseau"), item(latex=rf"\texttt{{{net.netmask}}}", text=str(net.netmask)))
    else:
        res.add(T("Masque de sous-réseau"), item(latex=rf"\texttt{{{net.netmask}}}", text=str(net.netmask)), primary=True)
    pairs = [(T("notation CIDR"), rf"\texttt{{/{plen}}}"), (T("masque"), rf"\texttt{{{net.netmask}}}"),
             (T("masque inverse (wildcard)"), rf"\texttt{{{net.hostmask}}}"),
             (T("nombre d'adresses"), rf"2^{{{32 - plen}}} = {total}"),
             (T("hôtes utilisables"), rf"2^{{{32 - plen}}} - 2 = {usable}" if plen <= 30 else str(usable))]
    tpairs = [(a, re.sub(r"\\texttt\{([^}]*)\}", r"\1", b).replace("^{", "^").replace("}", "").replace(" - ", " − ")) for a, b in pairs]
    res.add(T("Détails"), [_table_item(pairs, tpairs)] + [x for x in [_hosts_note(plen)] if x])
    mb = _dotted_bits(int(net.netmask))
    it = item(latex=rf"\texttt{{{mb}}}", text=mb, caption=T("%(n)s bits à 1 (réseau) suivis de %(h)s bits à 0 (hôtes)", n=plen, h=32 - plen))
    it["narrow"] = r"\begin{array}{l}" + rf"\texttt{{{_split_bits(mb)[0]}}} \\ \texttt{{{_split_bits(mb)[1]}}}" + r"\end{array}"
    res.add(T("En binaire"), it)
    return True


def _ipv6(q, low, res):
    import ipaddress
    m = re.search(r"(?<![\w:])([0-9a-f]{0,4}(?::[0-9a-f]{0,4}){2,7})(?:\s*/\s*(\d{1,3}))?(?![\w:])", q, re.I)
    if not m or not (("::" in m.group(1)) or m.group(1).count(":") == 7) or not re.search(r"ipv6|adresse|address|r[eé]seau|network|"
                                                                                         r"d[eé]velopp|expand|compress|abr[eé]g|prefix|pr[eé]fixe", low):
        return False
    try:
        a = ipaddress.IPv6Address(m.group(1))
    except ValueError:
        raise ParseError(T("Adresse IPv6 invalide : « %(ip)s ».", ip=m.group(1)))
    shown = m.group(1) + (f"/{m.group(2)}" if m.group(2) else "")
    res.interpretation(rf"\texttt{{{shown}}}", shown)
    full = a.exploded
    res.add(T("Forme développée") if re.search(r"d[eé]velopp|expand|compl[eè]te|full", low) or "::" in m.group(1) else T("Forme abrégée"),
            item(latex=rf"\texttt{{{full if ('::' in m.group(1) or re.search(r'd[eé]velopp|expand', low)) else a.compressed}}}",
                 text=full if ("::" in m.group(1) or re.search(r"d[eé]velopp|expand", low)) else a.compressed), primary=True)
    pairs = [(T("forme abrégée"), rf"\texttt{{{a.compressed}}}"), (T("forme développée"), rf"\texttt{{{full}}}")]
    if m.group(2):
        plen = int(m.group(2))
        if plen > 128:
            raise ParseError(T("Préfixe invalide : /%(p)s (de /0 à /128 en IPv6).", p=plen))
        net = ipaddress.IPv6Network(f"{a}/{plen}", strict=False)
        pairs += [(T("réseau"), rf"\texttt{{{net.network_address}/{plen}}}"), (T("nombre d'adresses"), rf"2^{{{128 - plen}}}")]
    tpairs = [(x, re.sub(r"\\texttt\{([^}]*)\}", r"\1", y).replace("^{", "^").replace("}", "")) for x, y in pairs]
    res.add(T("Détails"), [_table_item(pairs, tpairs)])
    kind = (T("adresse de documentation (2001:db8::/32)") if a in ipaddress.IPv6Network("2001:db8::/32") else
            T("adresse locale au lien (fe80::/10)") if a.is_link_local else T("adresse de bouclage (::1)") if a.is_loopback else
            T("adresse locale unique (fc00::/7)") if a in ipaddress.IPv6Network("fc00::/7") else
            T("adresse de multidiffusion (ff00::/8)") if a.is_multicast else T("adresse unicast globale") if a.is_global else T("adresse réservée"))
    res.add(T("Type d'adresse"), [note(kind), note(T("Abréviation : zéros de tête omis dans chaque groupe et une seule suite de groupes nuls remplacée par « :: ».")) ])
    return True


# ================================================================== character codes

_CONTROL = ["NUL", "SOH", "STX", "ETX", "EOT", "ENQ", "ACK", "BEL", "BS", "HT", "LF", "VT", "FF", "CR", "SO", "SI", "DLE", "DC1",
            "DC2", "DC3", "DC4", "NAK", "SYN", "ETB", "CAN", "EM", "SUB", "ESC", "FS", "GS", "RS", "US"]


def _char_name(c):
    o = ord(c)
    if o < 32:
        return _CONTROL[o] + T(" (caractère de contrôle)")
    if o == 127:
        return "DEL" + T(" (caractère de contrôle)")
    if c == " ":
        return "SPACE"
    return unicodedata.name(c, "?")


def _show_char(c):
    o = ord(c)
    if o < 33 or o == 127:
        return r"\text{" + (_CONTROL[o] if o < 32 else "SP" if o == 32 else "DEL") + "}"
    return _code(c) if o < 0x2000 else r"\text{" + c + "}"


def _utf8_steps(c):
    """Bit pattern of the UTF-8 encoding of one character."""
    o = ord(c)
    data = c.encode("utf-8")
    n = len(data)
    if n == 1:
        return None
    lead_bits = 7 - n
    total = lead_bits + 6 * (n - 1)
    b = f"{o:0{total}b}"
    parts = [b[:lead_bits]] + [b[lead_bits + 6 * k: lead_bits + 6 * (k + 1)] for k in range(n - 1)]
    tmpl = ["1" * n + "0" + "x" * lead_bits] + ["10xxxxxx"] * (n - 1)
    filled = ["1" * n + "0" + parts[0]] + ["10" + p for p in parts[1:]]
    return tmpl, parts, filled, data


def _char_codes(q, low, res):
    s = q.strip().rstrip(" ?")
    m = (re.match(r"^(?:le\s+|la\s+)?(?:code|valeur|num[eé]ro)\s+(ascii|unicode|utf-?8)\s*(?:de|du\s+caract[eè]re|des\s+caract[eè]res|d')\s*(.+)$", s, re.I)
         or re.match(r"^(?:le\s+)?point\s+de\s+code\s+(?:unicode\s+)?(?:de|du\s+caract[eè]re|d')\s*(.+)$", s, re.I)
         or re.match(r"^(?:the\s+)?(ascii|unicode|utf-?8)\s+(?:code|value|number|code\s+point|codes|values)\s+(?:of|for)\s+(?:the\s+(?:character|letter|string)\s+)?(.+)$", s, re.I)
         or re.match(r"^(?:the\s+)?(?:code\s+point|character\s+code|char\s+code)\s+(?:of|for)\s+(.+)$", s, re.I)
         or re.match(r"^(?:l'\s*)?(?:encodage|codage|repr[eé]sentation)\s+(utf-?8|utf-?16|ascii|unicode)\s+(?:de|du\s+caract[eè]re|d')\s*(.+)$", s, re.I)
         or re.match(r"^(?:the\s+)?(utf-?8|utf-?16|ascii|unicode)\s+(?:encoding|representation|bytes)\s+(?:of|for)\s+(.+)$", s, re.I)
         or re.match(r"^(utf-?8|utf-?16)\s+(?:de|of|du\s+caract[eè]re)\s+(.+)$", s, re.I))
    rev = None
    if not m:
        m2 = (re.match(r"^(.+?)\s+(?:en|in|to)\s+(utf-?8|utf-?16|ascii|unicode)$", s, re.I))
        if m2 and len(_payload(m2.group(1))) <= 24 and not re.fullmatch(r"\d+", _payload(m2.group(1))):
            kind, text = m2.group(2), _payload(m2.group(1))
        else:
            # from a code: « caractère ASCII 65 », « caractère Unicode U+00E9 », "character with code 97", "U+1F600"
            r = (re.match(r"^(?:le\s+)?caract[eè]re\s+(?:ascii\s+|unicode\s+)?(?:de\s+code\s+|num[eé]ro\s+|n°\s*)?(u\+[0-9a-f]{4,6}|0x[0-9a-f]+|\d+)$", s, re.I)
                 or re.match(r"^(?:the\s+)?(?:ascii\s+|unicode\s+)?(?:character|char)\s+(?:with\s+code\s+|for\s+code\s+|number\s+|code\s+)?(u\+[0-9a-f]{4,6}|0x[0-9a-f]+|\d+)$", s, re.I)
                 or re.match(r"^(?:chr|char)\s*\(\s*(\d+|0x[0-9a-f]+)\s*\)$", s, re.I)
                 or re.match(r"^(u\+[0-9a-f]{4,6})$", s, re.I)
                 or re.match(r"^(?:ascii|unicode)\s+(\d+|u\+[0-9a-f]{4,6})$", s, re.I))
            if not r:
                return False
            tok = r.group(1).lower()
            o = int(tok[2:], 16) if tok.startswith(("u+", "0x")) else int(tok)
            if o > 0x10FFFF or 0xD800 <= o <= 0xDFFF:
                raise ParseError(T("Point de code invalide : %(c)s (de 0 à 10FFFF hors U+D800–U+DFFF).", c=r.group(1)))
            rev = chr(o)
            kind, text = ("ascii" if "ascii" in low else "unicode"), rev
    else:
        g = m.groups()
        kind, text = (g[0] or "unicode") if len(g) == 2 else "unicode", _payload(g[-1])
        text = re.sub(r"^(?:la\s+lettre|le\s+caract[eè]re|the\s+letter|the\s+character)\s+", "", text, flags=re.I)
        text = _payload(text)
        if kind.lower().startswith("d"):
            kind = "unicode"
    kind = kind.lower().replace("-", "")
    if not text or len(text) > 24:
        raise ParseError(T("Donnez de 1 à 24 caractères, par ex. « code ASCII de A »."))
    if rev is None and re.fullmatch(r"\d{2,}", text):
        return False
    if len(text) == 1:
        return _one_char(res, text, kind, from_code=rev is not None)
    return _many_chars(res, text, kind)


def _one_char(res, c, kind, from_code=False):
    o = ord(c)
    name = _char_name(c)
    res.interpretation(rf"\text{{{T('caractère')}}}\ {_show_char(c)}", f"{T('caractère')} U+{o:04X}")
    u8 = c.encode("utf-8")
    hex8 = " ".join(f"{b:02X}" for b in u8)
    if from_code:
        res.add(T("Caractère"), [item(latex=_show_char(c), text=c if o > 32 and o != 127 else name), note(_quoted(name))], primary=True)
    elif kind == "utf8":
        res.add(T("Encodage UTF-8"), item(latex=rf"\texttt{{{hex8}}}", text=hex8,
                                          caption=T("%(n)s octet(s) en hexadécimal", n=len(u8))), primary=True)
    elif kind == "utf16":
        u16 = c.encode("utf-16-be").hex().upper()
        u16 = " ".join(u16[i:i + 4] for i in range(0, len(u16), 4))
        res.add(T("Encodage UTF-16"), item(latex=rf"\texttt{{{u16}}}", text=u16, caption=T("unités de 16 bits (gros-boutiste)")), primary=True)
    else:
        res.add(T("Code ASCII") if kind == "ascii" and o < 128 else T("Point de code Unicode"),
                [item(latex=str(o), text=str(o), caption=T("en décimal")),
                 item(latex=rf"\texttt{{U+{o:04X}}}", text=f"U+{o:04X}")], primary=True)
    pairs = [(T("décimal"), str(o)), (T("hexadécimal"), rf"\texttt{{{o:X}}}"), (T("binaire"), rf"\texttt{{{o:0{max(8, o.bit_length())}b}}}"),
             (T("point de code"), rf"\texttt{{U+{o:04X}}}"), ("UTF-8", rf"\texttt{{{hex8}}}"),
             (T("entité HTML"), rf"\texttt{{\&\#{o};}}")]
    tpairs = [(T("décimal"), str(o)), (T("hexadécimal"), f"{o:X}"), (T("binaire"), f"{o:0{max(8, o.bit_length())}b}"),
              (T("point de code"), f"U+{o:04X}"), ("UTF-8", hex8), (T("entité HTML"), _quoted(f"&#{o};"))]
    out = [_table_item(pairs, tpairs), note(T("Nom Unicode") + colon() + _quoted(name))]
    if kind == "ascii" and o > 127:
        out.append(note(T("Ce caractère n'est pas dans la table ASCII (codes 0 à 127) : son point de code Unicode est donné.")))
    res.add(T("Codes"), out)
    steps = _utf8_steps(c)
    if steps:
        tmpl, parts, filled, _ = steps
        lat = (rf"\text{{U+{o:04X}}} = \texttt{{{' '.join(parts)}}}_2 \\ \texttt{{{' '.join(tmpl)}}} \to \texttt{{{' '.join(filled)}}}"
               rf" = \texttt{{{hex8}}}")
        it = item(latex=r"\begin{gathered}" + lat + r"\end{gathered}",
                  text=f"U+{o:04X} = {' '.join(parts)} ; {' '.join(tmpl)} → {' '.join(filled)} = {hex8}".replace(" ; ", pick(" ; ", "; ")),
                  caption=T("les bits du point de code remplissent les x du gabarit"))
        it["narrow"] = (r"\begin{array}{l}" + rf"\text{{U+{o:04X}}} = \texttt{{{' '.join(parts)}}}_2 \\ \texttt{{{' '.join(tmpl)}}} \\ "
                        rf"\to \texttt{{{' '.join(filled)}}} \\ = \texttt{{{hex8}}}" + r"\end{array}")
        res.add(T("Encodage UTF-8, méthode"), [it, note(T("UTF-8 code U+0000–U+007F sur 1 octet, jusqu'à U+07FF sur 2, U+FFFF sur 3 et U+10FFFF sur 4."))])
    return True


def _many_chars(res, text, kind):
    res.interpretation(rf"\text{{{T('codes des caractères de')}}}\ {_qt(text)}", f"{T('codes des caractères de')} {_quoted(text)}")
    rows, trows = [], []
    for c in text:
        o = ord(c)
        u8 = " ".join(f"{b:02X}" for b in c.encode("utf-8"))
        rows.append(rf"{_show_char(c)} & {o} & \texttt{{{o:X}}} & \texttt{{{u8}}}")
        trows.append(f"{c if o > 32 else _char_name(c)}{colon()}{o}")
    head = rf"\text{{{T('car.')}}} & \text{{{T('déc.')}}} & \text{{hex}} & \text{{UTF-8}} \\ \hline "
    codes = " ".join(str(ord(c)) for c in text)
    res.add(T("Codes") if kind != "utf8" else T("Encodage UTF-8"),
            item(latex=rf"\texttt{{{' '.join(f'{b:02X}' for b in text.encode('utf-8'))}}}", text=" ".join(f"{b:02X}" for b in text.encode("utf-8")))
            if kind == "utf8" else item(latex=codes, text=codes, caption=T("en décimal")), primary=True)
    res.add(T("Table"), item(latex=r"\begin{array}{c|r|r|l}" + head + r" \\ ".join(rows) + r"\end{array}", text=pick(" ; ", "; ").join(trows)))
    nonascii = [c for c in text if ord(c) > 127]
    if kind == "ascii" and nonascii:
        res.add(T("Remarque"), note(T("Caractères hors ASCII (codes > 127) : %(c)s ; leurs points de code Unicode sont donnés.", c=" ".join(nonascii))))
    return True


# ================================================================== Base64

_B64 = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"


def _base64(q, low, res):
    if not re.search(r"base\s*-?\s*64", low):
        return False
    s = q.strip()
    dec = (re.match(r"^(?:d[eé]coder|decode|d[eé]codage(?:\s+(?:de|du))?)\s+(?:le\s+|la\s+cha[iî]ne\s+|the\s+(?:string\s+)?)?(?:base\s*-?\s*64\s+)?(.+?)(?:\s+(?:en|from|depuis|de|du)\s+base\s*-?\s*64)?$", s, re.I)
           or re.match(r"^base\s*-?\s*64\s+(?:decode|d[eé]codage(?:\s+(?:de|du))?|d[eé]cod[eé]e?)\s*:?\s*(.+)$", s, re.I)
           or re.match(r"^(.+?)\s+(?:base\s*-?\s*64\s+decoded|d[eé]cod[eé]e?\s+(?:en|depuis|de)\s+base\s*-?\s*64)$", s, re.I))
    if dec and re.search(r"d[eé]cod", low):
        return _b64_decode(res, _payload(dec.group(1)))
    enc = (re.match(r"^(?:encoder|encode|coder|convertir|convert)\s+(.+?)\s+(?:en|in|to|into|avec)\s+base\s*-?\s*64$", s, re.I)
           or re.match(r"^base\s*-?\s*64\s+(?:encode|encoding|de|of|du\s+texte|du\s+mot|d')\s*(.+)$", s, re.I)
           or re.match(r"^(?:l'\s*)?(?:encodage|codage)\s+(?:en\s+)?base\s*-?\s*64\s+(?:de|du\s+texte|du\s+mot|d')\s*(.+)$", s, re.I)
           or re.match(r"^(?:the\s+)?base\s*-?\s*64\s+(?:encoding|representation)\s+of\s+(.+)$", s, re.I)
           or re.match(r"^(.+?)\s+(?:en|in|to)\s+base\s*-?\s*64$", s, re.I))
    if enc:
        text = _payload(enc.group(1))
        if re.fullmatch(r"-?\d+", text) and not re.search(r"encod|cod", low):
            return False                     # « 255 en base 64 »: a numeral system
        return _b64_encode(res, text)
    return False


def _chain_narrow(rows):
    """Four-column rows « a & b & c & d » as « a (b) / → c → d » lines, for narrow screens."""
    out = []
    for r in rows:
        a, b, c, d = r.split(" & ")
        out.append(rf"{a}\ ({b}) \\ \quad \to {c} \to {d}")
    return r"\begin{array}{l}" + r" \\ ".join(out) + r"\end{array}"


def _b64_groups(data):
    rows, trows = [], []
    for k in range(0, min(len(data), 15), 3):
        chunk = data[k:k + 3]
        bits = "".join(f"{b:08b}" for b in chunk)
        pad = (3 - len(chunk)) % 3
        bits += "0" * ((6 - len(bits) % 6) % 6)
        idx = [int(bits[i:i + 6], 2) for i in range(0, len(bits), 6)]
        chars = "".join(_B64[i] for i in idx) + "=" * pad
        txt_chunk = chunk.decode("utf-8", "replace") if all(32 <= b < 127 for b in chunk) else "·" * len(chunk)
        idx_tex = _SP.join(str(i) for i in idx)
        rows.append(rf"{_code(txt_chunk)} & \texttt{{{' '.join(f'{b:02X}' for b in chunk)}}} & {idx_tex} & {_code(chars)}")
        trows.append(f"{txt_chunk} → {' '.join(f'{b:02X}' for b in chunk)} → {' '.join(str(i) for i in idx)} → {chars}")
    return rows, trows


def _b64_encode(res, text):
    import base64
    if not text:
        raise ParseError(T("Donnez un texte à encoder, par ex. « encoder Bonjour en base64 »."))
    data = text.encode("utf-8")
    out = base64.b64encode(data).decode()
    res.interpretation(rf"\text{{base64}}\left({_qt(text)}\right)", f"base64({_quoted(text)})")
    it = item(latex=_code(out), text=out)
    if len(out) > 40:
        it["narrow"] = r"\begin{array}{l}" + r" \\ ".join(_code(out[i:i + 32]) for i in range(0, len(out), 32)) + r"\end{array}"
    res.add(T("Encodage base64"), it, primary=True)
    first = data[:3]
    b24 = "".join(f"{b:08b}" for b in first)
    b24p = b24 + "0" * ((6 - len(b24) % 6) % 6)
    sext = [b24p[i:i + 6] for i in range(0, len(b24p), 6)]
    sext_tex = _CSP.join(str(int(x, 2)) for x in sext)
    detail = item(latex=rf"\texttt{{{' '.join(f'{b:08b}' for b in first)}}} \to \texttt{{{' '.join(sext)}}} \to "
                        rf"{sext_tex} \to {_code(''.join(_B64[int(x, 2)] for x in sext))}",
                  text=f"{' '.join(f'{b:08b}' for b in first)} → {' '.join(sext)} → {', '.join(str(int(x, 2)) for x in sext)} → "
                       f"{''.join(_B64[int(x, 2)] for x in sext)}",
                  caption=T("premier groupe : 3 octets = 24 bits = 4 blocs de 6 bits, chacun indexe l'alphabet A–Z a–z 0–9 + /"))
    detail["narrow"] = (r"\begin{array}{l}" + rf"\texttt{{{' '.join(f'{b:08b}' for b in first)}}} \\ \to \texttt{{{' '.join(sext)}}} \\ "
                        rf"\to {sext_tex} \to {_code(''.join(_B64[int(x, 2)] for x in sext))}" + r"\end{array}")
    rows, trows = _b64_groups(data)
    head = rf"\text{{{T('texte')}}} & \text{{{T('octets')}}} & \text{{{T('indices')}}} & \text{{base64}} \\ \hline "
    tab = item(latex=r"\begin{array}{l|l|l|l}" + head + r" \\ ".join(rows) + r"\end{array}", text=pick(" ; ", "; ").join(trows),
               caption=T("par groupes de 3 octets") + (T(" (5 premiers groupes)") if len(data) > 15 else ""))
    tab["narrow"] = _chain_narrow(rows)
    pad = (3 - len(data) % 3) % 3
    res.add(T("Méthode"), [detail, tab,
                           note(T("Le texte est d'abord encodé en UTF-8 (%(n)s octets) ; %(p)s", n=len(data),
                                  p=(T("le dernier groupe incomplet est complété par %(k)s « = ».", k=pad) if pad else
                                     T("la longueur est un multiple de 3, donc pas de « = » final."))))])
    res.add(T("Tailles"), note(T("%(n)s octets → %(m)s caractères base64 (4 caractères pour 3 octets, soit environ +33 %%).", n=len(data), m=len(out))))
    return True


def _b64_decode(res, text):
    import base64
    import binascii
    raw = re.sub(r"\s+", "", text)
    if not raw or not re.fullmatch(r"[A-Za-z0-9+/\-_]+={0,2}", raw):
        raise ParseError(T("Chaîne base64 invalide : seuls A–Z, a–z, 0–9, +, / (ou - et _) et un « = » final sont permis."))
    urlsafe = bool(re.search(r"[-_]", raw))
    padded = raw + "=" * ((4 - len(raw) % 4) % 4)
    try:
        data = (base64.urlsafe_b64decode if urlsafe else base64.b64decode)(padded)
    except (binascii.Error, ValueError):
        raise ParseError(T("Chaîne base64 invalide : seuls A–Z, a–z, 0–9, +, / (ou - et _) et un « = » final sont permis."))
    res.interpretation(rf"\text{{{T('décodage base64 de')}}}\ {_qt(raw)}", f"{T('décodage base64 de')} {raw}")
    try:
        out = data.decode("utf-8")
        printable = all(c.isprintable() or c in "\n\t" for c in out)
    except UnicodeDecodeError:
        out, printable = None, False
    hexs = " ".join(f"{b:02X}" for b in data)
    if out is not None and printable:
        res.add(T("Texte décodé"), item(latex=_code(out), text=out, caption=T("octets lus en UTF-8")), primary=True)
        oct_it = item(latex=rf"\texttt{{{hexs}}}" if len(data) <= 24 else rf"\texttt{{{hexs[:71]}…}}", text=hexs)
        lines = [" ".join(f"{b:02X}" for b in data[i:i + 8]) for i in range(0, min(len(data), 24), 8)]
        oct_it["narrow"] = r"\begin{array}{l}" + r" \\ ".join(rf"\texttt{{{x}}}" for x in lines) + r"\end{array}"
        res.add(T("Octets"), oct_it)
    else:
        res.add(T("Octets décodés"), item(latex=rf"\texttt{{{hexs[:95]}}}", text=hexs, caption=T("pas du texte UTF-8 lisible")), primary=True)
    clean = raw.replace("-", "+").replace("_", "/").rstrip("=")
    rows, trows = [], []
    for k in range(0, min(len(clean), 20), 4):
        chunk = clean[k:k + 4]
        idx = [_B64.index(ch) for ch in chunk]
        bits = "".join(f"{i:06b}" for i in idx)
        nb = len(bits) // 8
        bts = bytes(int(bits[8 * j: 8 * j + 8], 2) for j in range(nb))
        shown = bts.decode("utf-8", "replace") if all(32 <= b < 127 for b in bts) else "·" * nb
        idx_tex = _SP.join(str(i) for i in idx)
        rows.append(rf"{_code(chunk)} & {idx_tex} & \texttt{{{' '.join(f'{b:02X}' for b in bts)}}} & {_code(shown)}")
        trows.append(f"{chunk} → {' '.join(str(i) for i in idx)} → {' '.join(f'{b:02X}' for b in bts)} → {shown}")
    head = rf"\text{{base64}} & \text{{{T('indices')}}} & \text{{{T('octets')}}} & \text{{{T('texte')}}} \\ \hline "
    dtab = item(latex=r"\begin{array}{l|l|l|l}" + head + r" \\ ".join(rows) + r"\end{array}", text=pick(" ; ", "; ").join(trows),
                caption=T("chaque caractère vaut 6 bits ; 4 caractères redonnent 3 octets"))
    dtab["narrow"] = _chain_narrow(rows)
    res.add(T("Méthode"), [dtab,
                           note(T("Variante « URL » (- et _ au lieu de + et /) reconnue.") if urlsafe else
                                T("Les « = » finaux ne portent pas de données : ils complètent le dernier groupe."))])
    return True


# ================================================================== hashes and checksums

_ALGOS = [("sha3-512", r"sha-?3[- ]?512"), ("sha3-256", r"sha-?3[- ]?256"), ("sha512", r"sha-?512"), ("sha384", r"sha-?384"),
          ("sha256", r"sha-?256|sha-?2\b"), ("sha224", r"sha-?224"), ("sha1", r"sha-?1\b|sha\b"), ("md5", r"md-?5"),
          ("crc32", r"crc-?32|crc\b"), ("adler32", r"adler-?32")]
_ALGO_RE = "|".join(p for _, p in _ALGOS)
_ALGO_NAMES = {"sha3-512": "SHA3-512", "sha3-256": "SHA3-256", "sha512": "SHA-512", "sha384": "SHA-384", "sha256": "SHA-256",
               "sha224": "SHA-224", "sha1": "SHA-1", "md5": "MD5", "crc32": "CRC-32", "adler32": "Adler-32"}


def _hashes(q, low, res):
    if not re.search(rf"(?:{_ALGO_RE})", low):
        return False
    s = q.strip()
    a = rf"({_ALGO_RE})"
    m = (re.match(rf"^(?:l'\s*|la\s+|le\s+)?(?:empreinte|hachage|hash|condensat|somme\s+de\s+contr[oô]le|checksum|valeur\s+de\s+hachage)?\s*"
                  rf"(?:en\s+|de\s+type\s+)?{a}\s+(?:de|du\s+(?:texte|mot)|d'|des\s+caract[eè]res)\s*(.+)$", s, re.I)
         or re.match(rf"^(?:the\s+)?{a}\s*(?:hash|digest|checksum|sum|hash\s+value)?\s+(?:of|for)\s+(?:the\s+(?:string|text|word)\s+)?(.+)$", s, re.I)
         or re.match(rf"^(?:hash(?:er)?|hacher|compute)\s+(.+?)\s+(?:en|avec|with|using|in)\s+{a}$", s, re.I)
         or re.match(rf"^{a}\s*\(\s*(.+?)\s*\)$", s, re.I)
         or re.match(rf"^{a}\s+(.+)$", s, re.I))
    if not m:
        return False
    g = m.groups()
    algo_tok, text = (g[1], g[0]) if re.fullmatch(_ALGO_RE, g[1].strip().lower()) and not re.fullmatch(_ALGO_RE, g[0].strip().lower()) else (g[0], g[1])
    algo = next(k for k, p in _ALGOS if re.fullmatch(p, algo_tok.strip().lower()))
    text = _payload(text)
    return _hash_report(res, algo, text)


def _hash_report(res, algo, text):
    import hashlib
    import zlib
    data = text.encode("utf-8")
    name = _ALGO_NAMES[algo]
    res.interpretation(rf"\text{{{name}}}\left({_qt(text)}\right)", f"{name}({_quoted(text)})")
    if algo in ("crc32", "adler32"):
        v = (zlib.crc32(data) if algo == "crc32" else zlib.adler32(data)) & 0xFFFFFFFF
        res.add(name, [item(latex=rf"\texttt{{{v:08X}}}", text=f"{v:08X}", caption=T("en hexadécimal")),
                       item(latex=str(v), text=str(v), caption=T("en décimal"))], primary=True)
        res.add(T("Remarques"), [note(T("Somme de contrôle sur 32 bits, calculée sur les %(n)s octets UTF-8 du texte : elle détecte les erreurs "
                                        "accidentelles mais n'est pas une fonction de hachage cryptographique.", n=len(data))),
                                 note(T("Polynôme CRC-32 (IEEE 802.3, zlib, PNG, ZIP) ; valeur de contrôle de « 123456789 » : CBF43926.")
                                      if algo == "crc32" else T("Adler-32 : deux sommes modulo 65521 (zlib)."))])
        return True
    h = hashlib.new(algo.replace("-", "_"), data).hexdigest()
    bits = len(h) * 4
    it = item(latex=rf"\texttt{{{h}}}" if len(h) <= 64 else r"\begin{array}{l}" + r" \\ ".join(rf"\texttt{{{h[i:i + 64]}}}" for i in range(0, len(h), 64)) + r"\end{array}",
              text=h, caption=T("%(b)s bits, %(n)s chiffres hexadécimaux", b=bits, n=len(h)))
    it["narrow"] = r"\begin{array}{l}" + r" \\ ".join(rf"\texttt{{{h[i:i + 32]}}}" for i in range(0, len(h), 32)) + r"\end{array}"
    res.add(T("Empreinte %(a)s", a=name), it, primary=True)
    notes = [note(T("Calculée sur les %(n)s octets UTF-8 du texte, sans retour à la ligne final (echo -n).", n=len(data)))]
    if algo in ("md5", "sha1"):
        notes.append(note(T("%(a)s n'est plus sûr : on sait fabriquer des collisions. Préférez SHA-256 ou SHA-3 pour la sécurité.", a=name)))
    notes.append(note(T("Une fonction de hachage est à sens unique : la moindre modification du texte change toute l'empreinte.")))
    res.add(T("Remarques"), notes)
    return True


# ================================================================== Unix time

def _unix_time(q, low, res):
    import datetime as dt
    if not re.search(r"unix|posix|epoch|timestamp|horodatage", low):
        return False
    from .dates import _parse_date
    s = q.strip().rstrip(" ?")
    if re.search(r"\b(?:actuel|maintenant|courant|current|now|aujourd'hui|today)\b", low) and not re.search(r"\d{3,}", s):
        res.volatile = True
        now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
        return _date_to_ts(res, now, s)
    m = re.search(r"(?<![\d.:/-])(-?\d{1,13})(?![\d.:/-])", s)
    rest = re.sub(r"\b(?:unix|posix|epoch|timestamp|horodatage|time|temps|heure|date|le|la|du|de|d'|en|to|into|the|of|convert(?:ir)?|"
                  r"secondes?|seconds?|ms|millisecondes?|milliseconds?|utc|gmt|lisible|readable|human|format|from|à|a|correspondant[e]?|"
                  r"au|aux|vers|for|as)\b", " ", s, flags=re.I)
    if m and re.fullmatch(r"\s*-?\d{1,13}\s*", rest):
        v = int(m.group(1))
        ms = bool(re.search(r"\bms\b|milli", low)) or abs(v) >= 10 ** 11
        secs = v / 1000 if ms else v
        if abs(secs) > 253402300799:
            raise ParseError(T("Horodatage hors de la plage des dates (années 1 à 9999)."))
        return _ts_to_date(res, v, secs, ms)
    # a date: « timestamp Unix du 1er janvier 2025 », "unix time of 2025-01-01 12:30"
    md = re.search(r"(?:de|du|of|for|pour|le|on|at|à)\s+(?:la\s+date\s+(?:du\s+)?|the\s+date\s+)?(.+)$", s, re.I)
    if not md:
        md = re.match(r"^(.+?)\s+(?:en|to|in)\s+(?:timestamp|horodatage|unix|posix|epoch)", s, re.I)
    if not md:
        return False
    body = md.group(1).strip()
    body = re.sub(r"\s*(?:utc|gmt|z)\s*$", "", body, flags=re.I)
    hh = mm_ = ss = 0
    mt = re.search(r"(?:\s+(?:à|a|at)\s+|\s+|T)(\d{1,2})\s*[:h]\s*(\d{2})(?:\s*:\s*(\d{2}))?\s*(?:min)?\s*$", body)
    if mt:
        hh, mm_, ss = int(mt.group(1)), int(mt.group(2)), int(mt.group(3) or 0)
        body = body[:mt.start()].strip()
        if hh > 23 or mm_ > 59 or ss > 59:
            raise ParseError(T("Heure invalide."))
    d = _parse_date(body, res)
    if d is None:
        return False
    moment = dt.datetime(d.year, d.month, d.day, hh, mm_, ss, tzinfo=dt.timezone.utc)
    return _date_to_ts(res, moment, s)


def _ts_to_date(res, v, secs, ms):
    import datetime as dt
    from .dates import _date_long
    epoch = dt.datetime(1970, 1, 1, tzinfo=dt.timezone.utc)
    moment = epoch + dt.timedelta(seconds=secs)
    res.interpretation(rf"\text{{{T('horodatage Unix')}}}\ {v}" + (r"\ \text{ms}" if ms else ""), f"{T('horodatage Unix')} {v}" + (" ms" if ms else ""))
    hms = moment.strftime("%H:%M:%S") + (f".{moment.microsecond // 1000:03d}" if ms and moment.microsecond else "")
    long = f"{_date_long(moment.date())}, {hms} UTC"
    res.add(T("Date (UTC)"), [item(latex=rf"\text{{{long}}}", text=long),
                              item(latex=rf"\texttt{{{moment.strftime('%Y-%m-%dT%H:%M:%S')}Z}}", text=moment.strftime("%Y-%m-%dT%H:%M:%S") + "Z",
                                   caption="ISO 8601")], primary=True)
    whole = int(secs // 1)
    days, rem = divmod(whole, 86400)
    h, r = divmod(rem, 3600)
    mi, se = divmod(r, 60)
    calc = [item(latex=rf"{whole} = {days} \times 86\,400 + {rem}", text=f"{whole} = {days} × 86400 + {rem}",
                 caption=T("jours entiers depuis le 1er janvier 1970 et secondes restantes")),
            item(latex=rf"{rem}\ \text{{s}} = {h}\ \text{{h}}\ {mi}\ \text{{min}}\ {se}\ \text{{s}}", text=f"{rem} s = {h} h {mi} min {se} s")]
    if ms:
        calc.insert(0, item(latex=rf"{v}\ \text{{ms}} = {secs:g}\ \text{{s}}", text=f"{v} ms = {secs:g} s",
                            caption=T("13 chiffres : horodatage en millisecondes")))
    res.add(T("Calcul"), calc)
    notes = [note(T("L'heure Unix compte les secondes écoulées depuis le 1er janvier 1970 à 00:00:00 UTC, sans les secondes intercalaires."))]
    if secs >= 2 ** 31:
        notes.append(note(T("Au-delà de 2 147 483 647 (19 janvier 2038, 03:14:07 UTC), la valeur ne tient plus dans un entier signé de 32 bits (bogue de l'an 2038).")))
    res.add(T("Remarques"), notes)
    return True


def _date_to_ts(res, moment, s):
    from .dates import _date_long
    import datetime as dt
    epoch = dt.datetime(1970, 1, 1, tzinfo=dt.timezone.utc)
    ts = int((moment - epoch).total_seconds())
    when = f"{_date_long(moment.date())}, {moment.strftime('%H:%M:%S')} UTC"
    res.interpretation(rf"\text{{{T('horodatage Unix de')}}}\ \text{{{when}}}", f"{T('horodatage Unix de')} {when}")
    res.add(T("Horodatage Unix"), [item(latex=str(ts), text=str(ts), caption=T("secondes depuis le 1er janvier 1970, 00:00:00 UTC")),
                                   item(latex=rf"{ts}000\ \text{{ms}}", text=f"{ts}000 ms", caption=T("en millisecondes"))], primary=True)
    days, rem = divmod(ts, 86400)
    res.add(T("Calcul"), [item(latex=rf"{days} \times 86\,400 + {rem} = {ts}", text=f"{days} × 86400 + {rem} = {ts}",
                               caption=T("%(d)s jours depuis le 1er janvier 1970, plus %(r)s s dans la journée", d=days, r=rem))])
    res.add(T("Remarques"), [note(T("Heure lue en UTC : pour une heure locale, retranchez le décalage (Paris : 3600 s en hiver, 7200 s en été).")),
                             note(T("Les secondes intercalaires ne sont pas comptées."))])
    return True


# ================================================================== transfer time

_SIZE = r"(\d+(?:[.,]\d+)?)\s*(kio|mio|gio|tio|kib|mib|gib|tib|ko|mo|go|to|kb|mb|gb|tb|kbit|mbit|gbit|tbit|kbits|mbits|gbits|octets?|bytes?|bits?|o|b)(?![\w/])"
_RATE = (r"(\d+(?:[.,]\d+)?)\s*(k|m|g|t)?\s*(?:(bit|bits|b|o|octets?|bytes?)\s*/\s*s(?:ec(?:onde)?)?|(bps|bit/s|ops)|(b/s|o/s))(?![\w])")


def _size_bits(v, unit):
    low = unit.lower()
    binary = "i" in low and low not in ("bits", "bit")
    pref = {"k": 1, "m": 2, "g": 3, "t": 4}.get(low[0], 0) if low[0] in "kmgt" else 0
    if low in ("octet", "octets", "byte", "bytes", "o"):
        pref = 0
    base = 1024 if binary else 1000
    is_bit = low.endswith("bit") or low.endswith("bits") or (len(unit) >= 1 and unit[-1] == "b" and low not in ("kib", "mib", "gib", "tib"))
    if low in ("kib", "mib", "gib", "tib"):
        is_bit = False
    factor = base ** pref
    return v * factor * (1 if is_bit else 8), binary, is_bit


def _fmt_duration(sec):
    if sec < 1:
        return pick(f"{sec * 1000:.3g} ms", f"{sec * 1000:.3g} ms")
    parts = []
    d, r = divmod(sec, 86400)
    h, r = divmod(r, 3600)
    m, s = divmod(r, 60)
    if d >= 1:
        parts.append(f"{int(d)} {pick('j', 'd')}")
    if h >= 1 or parts:
        parts.append(f"{int(h)} h")
    if m >= 1 or parts:
        parts.append(f"{int(m)} min")
    s_txt = f"{s:.1f}".rstrip("0").rstrip(".") if abs(s - round(s)) > 0.05 else str(int(round(s)))
    parts.append(f"{s_txt} s")
    return " ".join(parts)


def _num(x):
    return float(x.replace(",", "."))


def _transfer_time(q, low, res):
    if not re.search(r"t[eé]l[eé]charg|transf[eé]r|download|upload|transfer|envo[iy]|copier|copy|combien\s+de\s+temps|how\s+long|dur[eé]e|temps|"
                     r"\btime\b|d[eé]bit|bande\s+passante|bandwidth|speed|vitesse", low):
        return False
    ms = re.search(_SIZE, q, re.I)
    mr = re.search(_RATE, q, re.I)
    if not (ms and mr) or ms.start() == mr.start():
        return False
    v, unit = _num(ms.group(1)), ms.group(2)
    bits, binary, is_bit = _size_bits(v, unit)
    rv = _num(mr.group(1))
    pref = (mr.group(2) or "").lower()
    kind = (mr.group(3) or mr.group(4) or mr.group(5) or "").lower()
    rate_is_byte = kind in ("o", "octet", "octets", "byte", "bytes", "ops", "o/s") or (mr.group(3) == "B") or (mr.group(5) == "B/s")
    rate = rv * {"": 1, "k": 1e3, "m": 1e6, "g": 1e9, "t": 1e12}[pref] * (8 if rate_is_byte else 1)
    if rate <= 0 or bits <= 0:
        raise ParseError(T("Taille et débit doivent être positifs."))
    t = bits / rate
    size_txt = f"{ms.group(1)} {unit}"
    rate_txt = mr.group(0).strip()
    res.interpretation(rf"\text{{{T('transfert de')} {size_txt} {T('à')} {rate_txt}}}", f"{T('transfert de')} {size_txt} {T('à')} {rate_txt}")
    res.add(T("Durée"), [item(latex=rf"\text{{{_fmt_duration(t)}}}", text=_fmt_duration(t)),
                         item(latex=rf"t \approx {t:.6g}\ \text{{s}}", text=f"t ≈ {t:.6g} s")], primary=True)
    unit_bits = T("bits")
    (bl, bt), (rl, rtx) = sci(bits, 6), sci(rate, 6)
    res.add(T("Calcul"), [item(latex=rf"t = \frac{{{bl}\ \text{{{unit_bits}}}}}{{{rl}\ \text{{bit/s}}}} \approx {t:.6g}\ \text{{s}}",
                               text=f"t = {bt} {unit_bits} / {rtx} bit/s ≈ {t:.6g} s",
                               caption=T("taille en bits divisée par le débit en bits par seconde (1 octet = 8 bits)"))])
    notes = []
    if not is_bit and not binary and unit.lower() not in ("o", "octet", "octets", "byte", "bytes"):
        alt = v * {"k": 1024, "m": 1024 ** 2, "g": 1024 ** 3, "t": 1024 ** 4}[unit.lower()[0]] * 8
        notes.append(note(T("Préfixes décimaux (1 Go = 10⁹ octets). Si la taille est en unités binaires (%(v)s %(u)s, 1 Gio = 2³⁰ octets) : %(t)s.",
                            v=ms.group(1), u=pick(unit[0].upper() + "i" + ("o" if unit.lower().endswith("o") else "B"), unit[0].upper() + "iB"),
                            t=_fmt_duration(alt / rate))))
    notes.append(note(T("Durée théorique au débit nominal, sans le surcoût des protocoles (comptez souvent 5 à 10 % de plus).")))
    res.add(T("Remarques"), notes)
    return True


_DUR = r"(\d+(?:[.,]\d+)?)\s*(h|heures?|hours?|hrs?|min|minutes?|mins?|s|sec|secondes?|seconds?|j|jours?|days?)(?![\w/])"
_DUR_S = {"h": 3600, "m": 60, "s": 1, "j": 86400, "d": 86400}


def _dur_text(v, unit):
    u = unit.lower()
    key = "min" if u.startswith("min") else ("h" if u.startswith("h") else ("s" if u.startswith("s") else pick("j", "d")))
    return f"{v} {key}"


def _dur_seconds(v, unit):
    u = unit.lower()
    key = "m" if u.startswith("min") else ("h" if u.startswith("h") else u[0])
    return _num(v) * _DUR_S[key]


def _fmt_rate(bps):
    for k, name in ((1e12, "Tbit/s"), (1e9, "Gbit/s"), (1e6, "Mbit/s"), (1e3, "kbit/s")):
        if bps >= k:
            return f"{bps / k:.4g} {name}"
    return f"{bps:.4g} bit/s"


def _fmt_bytes(nbytes):
    for k, fr, en in ((1e12, "To", "TB"), (1e9, "Go", "GB"), (1e6, "Mo", "MB"), (1e3, "ko", "kB")):
        if nbytes >= k:
            return f"{nbytes / k:.4g} {pick(fr, en)}"
    return f"{nbytes:.4g} {pick('octets', 'bytes')}"


def _rate_or_size(q, low, res):
    """« débit nécessaire pour 1 To en 1 heure » (rate = size / time); « taille d'une vidéo de 2 h à 8 Mbit/s » (size = rate × time)."""
    md = re.search(_DUR, low)
    if not md:
        return False
    ms = re.search(_SIZE, q, re.I)
    mr = re.search(_RATE, q, re.I)
    if ms and mr and ms.start() == mr.start():
        ms = None                        # « 8 Mbit/s » is a rate, not a size
    if ms and not mr and re.search(r"d[eé]bit|bande\s+passante|bandwidth|speed|vitesse|rate", low) and ms.start() != md.start():
        v, unit = _num(ms.group(1)), ms.group(2)
        bits, binary, _ = _size_bits(v, unit)
        sec = _dur_seconds(md.group(1), md.group(2))
        if sec <= 0 or bits <= 0:
            raise ParseError(T("Taille et durée doivent être positives."))
        rate = bits / sec
        size_txt, dur_txt = f"{ms.group(1)} {unit}", _dur_text(md.group(1), md.group(2))
        what = T("débit pour %(s)s en %(d)s", s=size_txt, d=dur_txt)
        res.interpretation(rf"\text{{{what}}}", what)
        (bl, bt) = sci(bits, 6)
        res.add(T("Débit nécessaire"), [item(latex=rf"\text{{{_fmt_rate(rate)}}}", text=_fmt_rate(rate)),
                                        item(latex=rf"\text{{{_fmt_bytes(rate / 8)}/s}}", text=f"{_fmt_bytes(rate / 8)}/s")], primary=True)
        res.add(T("Calcul"), item(latex=rf"\frac{{{bl}\ \text{{{T('bits')}}}}}{{{_g(sec)}\ \text{{s}}}} \approx {rate:.6g}\ \text{{bit/s}}",
                                  text=f"{bt} {T('bits')} / {_g(sec)} s ≈ {rate:.6g} bit/s",
                                  caption=T("taille en bits divisée par la durée en secondes (1 octet = 8 bits)")))
        res.add(T("Remarque"), note(T("Débit utile, sans le surcoût des protocoles : prévoyez 5 à 10 % de marge.")))
        return True
    if mr and not ms and re.search(r"taille|size|poids|volume|donn[eé]es|data|vid[eé]o|video|stream|flux|go\b|gb\b|combien", low) and mr.start() != md.start():
        rv = _num(mr.group(1))
        pref = (mr.group(2) or "").lower()
        kind = (mr.group(3) or mr.group(4) or mr.group(5) or "").lower()
        rate_is_byte = kind in ("o", "octet", "octets", "byte", "bytes", "ops", "o/s") or (mr.group(3) == "B") or (mr.group(5) == "B/s")
        rate = rv * {"": 1, "k": 1e3, "m": 1e6, "g": 1e9, "t": 1e12}[pref] * (8 if rate_is_byte else 1)
        sec = _dur_seconds(md.group(1), md.group(2))
        if sec <= 0 or rate <= 0:
            raise ParseError(T("Débit et durée doivent être positifs."))
        nbytes = rate * sec / 8
        rate_txt, dur_txt = mr.group(0).strip(), _dur_text(md.group(1), md.group(2))
        what = T("volume de %(d)s à %(r)s", d=dur_txt, r=rate_txt)
        res.interpretation(rf"\text{{{what}}}", what)
        res.add(T("Taille"), [item(latex=rf"\text{{{_fmt_bytes(nbytes)}}}", text=_fmt_bytes(nbytes)),
                              item(latex=rf"\text{{{nbytes / 2 ** 30:.4g} {pick('Gio', 'GiB')}}}", text=f"{nbytes / 2 ** 30:.4g} {pick('Gio', 'GiB')}")],
                primary=True)
        res.add(T("Calcul"), item(latex=rf"\frac{{{rate:.6g}\ \text{{bit/s}} \times {_g(sec)}\ \text{{s}}}}{{8}} \approx {nbytes:.6g}\ \text{{{T('octets')}}}",
                                  text=f"{rate:.6g} bit/s × {_g(sec)} s / 8 ≈ {nbytes:.6g} {T('octets')}",
                                  caption=T("débit × durée, divisé par 8 pour passer des bits aux octets")))
        res.add(T("Repères"), note(T("Vidéo en ligne, ordres de grandeur : 720p ≈ 3 Mbit/s, 1080p ≈ 5 à 8 Mbit/s, 4K ≈ 15 à 25 Mbit/s.")))
        return True
    return False


# ================================================================== URL encoding

def _url_code(q, low, res):
    from urllib.parse import quote, quote_plus, unquote_plus
    s = q.strip()
    m = (re.match(r"^encoder\s+en\s+url\s+(.+)$", s, re.I)
         or re.match(r"^(?:l'\s*)?(?:encodage|codage)\s+(?:url|pourcent|des\s+url)\s+(?:de|du\s+texte|d')\s*(.+)$", s, re.I)
         or re.match(r"^(?:encoder|encode|percent[- ]encode|url[- ]?encode|urlencode)\s+(?:pour\s+une\s+url\s+)?(.+?)(?:\s+(?:pour\s+une\s+url|en\s+url|for\s+a\s+url|as\s+a\s+url))?$", s, re.I)
         or re.match(r"^url\s+(?:encode|encoder|encodage)\s+(?:de\s+|d'\s*)?(.+)$", s, re.I)
         or re.match(r"^(.+?)\s+(?:url[- ]encoded|en\s+encodage\s+url)$", s, re.I))
    dec = (re.match(r"^(?:d[eé]coder|decode|url[- ]?decode|urldecode)\s+(?:l'\s*url\s+|the\s+url\s+)?(.+)$", s, re.I)
           or re.match(r"^url\s+(?:decode|d[eé]coder|d[eé]codage)\s+(?:de\s+|d'\s*)?(.+)$", s, re.I) or re.match(r"^(?:le\s+)?d[eé]codage\s+url\s+(?:de\s+)?(.+)$", s, re.I))
    if dec and re.search(r"url|%[0-9a-f]{2}", low) and not re.search(r"base\s*64|morse", low):
        raw = _payload(dec.group(1))
        out = unquote_plus(raw)
        res.interpretation(rf"\text{{{T('décodage URL de')}}}\ {_qt(raw)}", f"{T('décodage URL de')} {raw}")
        res.add(T("Texte décodé"), item(latex=_code(out), text=out), primary=True)
        seqs = sorted(set(re.findall(r"%[0-9A-Fa-f]{2}", raw)))
        if seqs:
            space = r"\text{" + T("espace") + "}"
            cells = [(_code(x), _code(unquote_plus(x)) if unquote_plus(x).strip() else space) for x in seqs[:12]]
            res.add(T("Séquences"), item(latex=r"\begin{array}{l|l}" + r" \\ ".join(f"{u} & {v}" for u, v in cells) + r"\end{array}",
                                         text=pick(" ; ", "; ").join(f"{x} → {unquote_plus(x)}" for x in seqs[:12])))
        return True
    if not m or not re.search(r"url|pourcent|percent", low):
        return False
    raw = _payload(m.group(1))
    if not raw:
        return False
    out = quote(raw, safe="")
    form = quote_plus(raw, safe="")
    res.interpretation(rf"\text{{{T('encodage URL de')}}}\ {_qt(raw)}", f"{T('encodage URL de')} {_quoted(raw)}")
    res.add(T("Encodage URL"), item(latex=_code(out), text=out, caption=T("encodage pourcent (RFC 3986)")), primary=True)
    if form != out:
        res.add(T("Dans un formulaire"), item(latex=_code(form), text=form, caption=T("application/x-www-form-urlencoded : l'espace devient +")))
    changed = sorted({c for c in raw if quote(c, safe="") != c}, key=raw.index)
    if changed:
        rows = [(r"\text{" + T("espace") + "}" if c == " " else _code(c), _code(quote(c, safe=""))) for c in changed[:12]]
        res.add(T("Caractères remplacés"), item(latex=r"\begin{array}{c|l}" + r" \\ ".join(f"{a} & {b}" for a, b in rows) + r"\end{array}",
                                                text=pick(" ; ", "; ").join(f"{T('espace') if c == ' ' else c} → {quote(c, safe='')}" for c in changed[:12])))
    res.add(T("Règle"), note(T("Seuls A–Z, a–z, 0–9 et - . _ ~ restent tels quels ; tout autre octet (en UTF-8) s'écrit %XX en hexadécimal.")))
    return True


# ================================================================== text tools

_VOWELS = set("aeiouyàâäéèêëîïôöùûüÿæœ")


def _letters(s):
    return [c for c in s if c.isalpha()]


def _letter_count(q, low, res):
    s = q.strip().rstrip(" ?")
    m = (re.match(r"^(?:le\s+)?(?:nombre\s+(?:de|d')|combien\s+(?:y\s+a-t-il\s+)?(?:de|d')|compter\s+les|compte\s+les)\s*"
                  r"(lettres|caract[eè]res|voyelles|consonnes)\s+(?:distinctes\s+|diff[eé]rentes\s+)?(?:dans|de|du|d'|a|pour|contient)\s*(.+)$", s, re.I)
         or re.match(r"^combien\s+de\s+(lettres|caract[eè]res|voyelles|consonnes)\s+(?:a|contient|compte|y\s+a-t-il\s+dans)\s+(.+)$", s, re.I)
         or re.match(r"^(?:the\s+)?(?:number\s+of|how\s+many|count(?:\s+the)?)\s+(letters|characters|chars|vowels|consonants)\s+"
                     r"(?:are\s+there\s+)?(?:in|of|for|does)\s+(.+?)(?:\s+(?:have|contain))?$", s, re.I)
         or re.match(r"^(?:the\s+)?(letter|character|char|vowel|consonant)\s+count\s+(?:of|for|in)\s+(.+)$", s, re.I))
    if not m:
        return False
    what, text = m.group(1).lower(), _payload(m.group(2))
    if not text or re.fullmatch(r"[\d\s.,^*/+()-]+", text):
        return False                         # digits of a number: handle_digits
    if re.fullmatch(r"(?:l'\s*|the\s+)?alphab[eê]t(?:\s+(?:fran[cç]ais|latin|anglais|english|latin))?", text, re.I):
        res.interpretation(rf"\text{{{T('lettres de l’alphabet latin')}}}", T("lettres de l’alphabet latin"))
        res.add(T("Nombre de lettres"), item(latex="26", text="26"), primary=True)
        res.add(T("Décompte"), note(T("6 voyelles (a, e, i, o, u, y) et 20 consonnes.")))
        return True
    letters = _letters(text)
    vowels = [c for c in letters if c.lower() in _VOWELS]
    cons = [c for c in letters if c.lower() not in _VOWELS]
    chars = len(text)
    nospace = len(re.sub(r"\s", "", text))
    distinct = len({strip_accents(c.lower()) for c in letters})
    key = ("letters" if what.startswith(("lettre", "letter")) else "vowels" if what.startswith(("voyelle", "vowel"))
           else "consonants" if what.startswith(("consonne", "consonant")) else "chars")
    res.interpretation(rf"\text{{{T('lettres de')}}}\ {_qt(text)}", f"{T('lettres de')} {_quoted(text)}")
    title, val = {"letters": (T("Nombre de lettres"), len(letters)), "vowels": (T("Nombre de voyelles"), len(vowels)),
                  "consonants": (T("Nombre de consonnes"), len(cons)), "chars": (T("Nombre de caractères"), chars)}[key]
    res.add(title, item(latex=str(val), text=str(val)), primary=True)
    pairs = [(T("lettres"), str(len(letters))), (T("lettres distinctes"), str(distinct)), (T("voyelles"), str(len(vowels))),
             (T("consonnes"), str(len(cons))), (T("caractères (espaces compris)"), str(chars)), (T("caractères sans les espaces"), str(nospace))]
    res.add(T("Décompte"), _table_item(pairs, pairs))
    if key in ("vowels", "consonants") and letters:
        res.add(T("Détail"), item(latex=r"\text{" + T("voyelles") + colon() + " ".join(vowels) + "}", text=T("voyelles") + colon() + " ".join(vowels)))
    res.add(T("Convention"), note(T("Voyelles comptées : a, e, i, o, u, y (avec leurs accents) ; les autres lettres sont des consonnes.")))
    return True


_WORD = re.compile(r"[^\W\d_]+(?:['’-][^\W\d_]+)*|\d+(?:[.,]\d+)?", re.U)


def _word_count(q, low, res):
    s = q.strip().rstrip(" ?") if not q.strip().endswith(("»", '"', "'", "”")) else q.strip()
    m = (re.match(r"^(?:le\s+)?(?:nombre\s+de|combien\s+(?:y\s+a-t-il\s+)?de|compter\s+les|compte\s+les)\s+mots\s+(?:dans|de|du\s+texte|d'|pour)\s*(.+)$", s, re.I)
         or re.match(r"^(?:the\s+)?(?:word\s+count|number\s+of\s+words|how\s+many\s+words(?:\s+are\s+there)?|count\s+(?:the\s+)?words)\s+(?:in|of|for)\s+(.+)$", s, re.I))
    if not m:
        return False
    text = _payload(m.group(1))
    if not text or re.match(r"(?:\d+|n|k)\s*(?:lettres|letters|caract[eè]res|characters|symboles|symbols)\b|(?:length|longueur)\s+\d", text, re.I) or \
            (not re.match(r"[«\"'“‘]", m.group(1).strip()) and re.search(r"\b(?:avec|sans|possibles?|form[eé]s|commen[cç]ant|contenant|"
                                                                    r"with|without|possible|formed|starting|containing)\b", text, re.I)):
        return False                         # « nombre de mots de 5 lettres avec … »: counting, not a text
    words = _WORD.findall(text)
    sentences = len([x for x in re.split(r"[.!?…]+", text) if x.strip()])
    res.interpretation(rf"\text{{{T('mots de')}}}\ {_qt(text if len(text) <= 60 else text[:57] + '...')}", f"{T('mots de')} {_quoted(text)}")
    res.add(T("Nombre de mots"), item(latex=str(len(words)), text=str(len(words))), primary=True)
    letters = _letters(text)
    pairs = [(T("mots"), str(len(words))), (T("phrases"), str(sentences)), (T("lettres"), str(len(letters))),
             (T("caractères (espaces compris)"), str(len(text))), (T("caractères sans les espaces"), str(len(re.sub(r"\s", "", text))))]
    if words:
        avg = sum(len(w) for w in words) / len(words)
        pairs.append((T("longueur moyenne d'un mot"), f"{avg:.2f}".rstrip("0").rstrip(".")))
    res.add(T("Décompte"), _table_item(pairs, pairs))
    from collections import Counter
    cnt = Counter(w.lower() for w in words)
    rep = [(w, k) for w, k in cnt.most_common(5) if k > 1]
    if rep:
        res.add(T("Mots répétés"), note(pick(" ; ", "; ").join(f"{w} × {k}" for w, k in rep)))
    res.add(T("Convention"), note(T("Un mot est une suite de lettres (traits d'union et apostrophes internes compris : « aujourd'hui » compte pour un) ou un nombre.")))
    return True


_MATH_WORDS = r"(?:la\s+|the\s+|a\s+)?(?:matrice|matrix|fonction|function|relation|application|map|f|g|h|sin|cos|tan|exp|ln|log|sqrt)\b"


def _reverse(q, low, res):
    s = q.strip().rstrip(" ?")
    m = (re.match(r"^(?:inverser|renverser|retourner|lire\s+[aà]\s+l'envers|[eé]crire\s+[aà]\s+l'envers|[eé]peler\s+[aà]\s+l'envers)\s+"
                  r"(le\s+mot|la\s+phrase|le\s+texte|la\s+cha[iî]ne|les\s+lettres\s+(?:de|du\s+mot))?\s*(.+)$", s, re.I)
         or re.match(r"^(?:reverse|spell)\s+(the\s+word|the\s+string|the\s+text|the\s+phrase|the\s+letters\s+of|the\s+name)?\s*(.+?)(?:\s+backwards)?$", s, re.I))
    cue = bool(m and m.group(1))
    if not m:
        m = (re.match(r"^()(?:le\s+mot\s+|la\s+phrase\s+)?(.+?)\s+(?:[aà]\s+l'envers|en\s+sens\s+inverse|[eé]crit\s+[aà]\s+l'envers)$", s, re.I)
             or re.match(r"^()(?:the\s+word\s+)?(.+?)\s+(?:backwards|reversed|spelled\s+backwards|in\s+reverse)$", s, re.I))
        cue = bool(m)
    if not m:
        return False
    text = _payload(m.group(2))
    if not text or re.match(_MATH_WORDS, text, re.I):
        return False
    if not cue and not re.fullmatch(r"[^\W\d_]{3,}", text):
        return False                         # « inverser 12345 », « inverser x^2 + 1 »: other handlers
    if re.fullmatch(r"[\d\s]+", text) and not re.search(r"mot|word|cha[iî]ne|string|texte|text", low):
        return False
    out = text[::-1]
    res.interpretation(rf"\text{{{T('texte à l’envers')}}}\colon\ {_qt(text)}", f"{T('texte à l’envers')}{colon()}{_quoted(text)}")
    res.add(T("À l'envers"), item(latex=_code(out), text=out), primary=True)
    norm = re.sub(r"[\W_]", "", strip_accents(text.lower()))
    if len(norm) > 1:
        res.add(T("Palindrome ?"), note(T("Oui : le texte se lit de la même façon dans les deux sens (casse, accents et ponctuation ignorés).")
                                        if norm == norm[::-1] else T("Non : le texte n'est pas un palindrome.")))
    return True


def _palindrome(q, low, res):
    if "palindrom" not in low:
        return False
    s = q.strip().rstrip(" ?")
    m = (re.match(r"^(?:est-ce\s+que\s+)?(?:le\s+mot\s+|la\s+phrase\s+|le\s+nombre\s+)?(.+?)\s+est(?:[- ](?:il|elle))?\s+(?:un\s+)?palindrome$", s, re.I)
         or re.match(r"^(?:is\s+)(?:the\s+(?:word|number|phrase)\s+)?(.+?)\s+a\s+palindrome$", s, re.I)
         or re.match(r"^(?:check\s+(?:if|whether)\s+)(.+?)\s+is\s+a\s+palindrome$", s, re.I)
         or re.match(r"^(?:palindrome|palindrome\s+check|test\s+de\s+palindrome)\s*:?\s*(.+)$", s, re.I)
         or re.match(r"^(.+?)\s+palindrome$", s, re.I))
    if not m:
        return False
    text = _payload(m.group(1))
    text = re.sub(r"^(?:le\s+mot|la\s+phrase|le\s+nombre|the\s+word|the\s+number)\s+", "", text, flags=re.I)
    text = _payload(text)
    if not text or re.match(r"(?:liste|list|des|les|nombres|numbers|mots|words)\b", text, re.I):
        return False
    norm = re.sub(r"[\W_]", "", strip_accents(text.lower()))
    if not norm:
        return False
    yes = norm == norm[::-1]
    res.interpretation(rf"{_qt(text)}\ \text{{{T('est-il un palindrome ?')}}}", f"{_quoted(text)} {T('est-il un palindrome ?')}")
    res.add(T("Réponse"), note((T("Oui : « %(t)s » est un palindrome.", t=text) if yes else T("Non : « %(t)s » n'est pas un palindrome.", t=text))
                               .replace("« ", pick("« ", "“")).replace(" »", pick(" »", "”"))), primary=True)
    rev = norm[::-1]
    res.add(T("Vérification"), [item(latex=rf"\begin{{array}}{{l|l}}\text{{{T('lu à l’endroit')}}} & {_code(norm)} \\ \text{{{T('lu à l’envers')}}} & {_code(rev)}\end{{array}}",
                                     text=f"{T('lu à l’endroit')}{colon()}{norm}{pick(' ; ', '; ')}{T('lu à l’envers')}{colon()}{rev}")]
            + ([note(T("Casse, accents, espaces et ponctuation sont ignorés."))] if norm != text else []))
    if not yes:
        k = next(i for i in range(len(norm)) if norm[i] != norm[-1 - i])
        res.add(T("Premier écart"), note(T("position %(i)s : « %(a)s » contre « %(b)s » à la position symétrique.", i=k + 1, a=norm[k], b=norm[-1 - k])
                                         .replace("« ", pick("« ", "“")).replace(" »", pick(" »", "”"))))
    return True


def _anagram_check(q, low, res):
    if "anagram" not in low:
        return False
    s = q.strip().rstrip(" ?")
    m = (re.match(r"^(?:est-ce\s+que\s+)?(?:les\s+mots\s+)?(.+?)\s+et\s+(.+?)\s+sont(?:[- ](?:ils|elles))?\s+(?:des\s+)?anagrammes(?:\s+l'un\s+de\s+l'autre)?$", s, re.I)
         or re.match(r"^(?:est-ce\s+que\s+)?(.+?)\s+est(?:[- ](?:il|elle))?\s+(?:une\s+|un\s+)?anagramme\s+de\s+(.+)$", s, re.I)
         or re.match(r"^(?:are\s+)(?:the\s+words\s+)?(.+?)\s+and\s+(.+?)\s+anagrams(?:\s+of\s+each\s+other)?$", s, re.I)
         or re.match(r"^(?:is\s+)(.+?)\s+an\s+anagram\s+of\s+(.+)$", s, re.I)
         or re.match(r"^(?:check\s+(?:if|whether)\s+)(.+?)\s+and\s+(.+?)\s+are\s+anagrams$", s, re.I)
         or re.match(r"^(?:anagrammes?|anagrams?)\s*:\s*(.+?)\s+(?:et|and|,)\s+(.+)$", s, re.I))
    if not m:
        return False
    a, b = _payload(m.group(1)), _payload(m.group(2))
    if not a or not b:
        return False
    na = sorted(re.sub(r"[\W_\d]", "", strip_accents(a.lower())))
    nb = sorted(re.sub(r"[\W_\d]", "", strip_accents(b.lower())))
    if not na or not nb:
        return False
    yes = na == nb and a.lower() != b.lower()
    res.interpretation(rf"{_qt(a)}\ \text{{{T('et')}}}\ {_qt(b)}\ \text{{{T('anagrammes ?')}}}", f"{_quoted(a)} {T('et')} {_quoted(b)} {T('anagrammes ?')}")
    msg = (T("Oui : « %(a)s » et « %(b)s » sont des anagrammes.", a=a, b=b) if yes else
           T("Ce sont les mêmes mots.") if na == nb else T("Non : « %(a)s » et « %(b)s » ne sont pas des anagrammes.", a=a, b=b))
    res.add(T("Réponse"), note(msg.replace("« ", pick("« ", "“")).replace(" »", pick(" »", "”"))), primary=True)
    res.add(T("Lettres triées"), item(latex=rf"\begin{{array}}{{l|l}}{_code(a)} & {_code(''.join(na))} \\ {_code(b)} & {_code(''.join(nb))}\end{{array}}",
                                      text=f"{a} → {''.join(na)}{pick(' ; ', '; ')}{b} → {''.join(nb)}"))
    if na != nb:
        from collections import Counter
        ca, cb = Counter(na), Counter(nb)
        extra_a, extra_b = "".join(sorted((ca - cb).elements())), "".join(sorted((cb - ca).elements()))
        res.add(T("Différences"), note(T("en trop dans le premier : %(a)s ; dans le second : %(b)s", a=extra_a or "—", b=extra_b or "—")
                                       .replace(" ; ", pick(" ; ", "; "))))
    res.add(T("Méthode"), note(T("Deux mots sont anagrammes s'ils utilisent exactement les mêmes lettres, autant de fois chacune (accents et espaces ignorés).")))
    return True


def _levenshtein(q, low, res):
    s = q.strip().rstrip(" ?")
    m = (re.match(r"^(?:la\s+)?distance\s+(?:de\s+levenshtein|d'[eé]dition|de\s+l'[eé]dition)\s+(?:entre\s+)?(.+?)\s+(?:et|,)\s+(.+)$", s, re.I)
         or re.match(r"^(?:the\s+)?(?:levenshtein|edit)\s+distance\s+(?:between\s+|of\s+|from\s+)?(.+?)\s+(?:and|to|,)\s+(.+)$", s, re.I)
         or re.match(r"^levenshtein\s*\(\s*(.+?)\s*,\s*(.+?)\s*\)$", s, re.I)
         # two bare words: "levenshtein distance kitten sitting", « distance de Levenshtein chien niche »
         or re.match(r"^(?:la\s+)?distance\s+(?:de\s+levenshtein|d'[eé]dition)\s+(?:entre\s+)?([^\s,]+),?\s+([^\s,]+)$", s, re.I)
         or re.match(r"^(?:the\s+)?(?:levenshtein|edit)\s+distance\s+(?:between\s+|of\s+)?([^\s,]+),?\s+([^\s,]+)$", s, re.I))
    if not m:
        return False
    a, b = _payload(m.group(1)), _payload(m.group(2))
    if not a or not b or len(a) > 60 or len(b) > 60:
        raise ParseError(T("Donnez deux mots de 60 caractères au plus, par ex. « distance de Levenshtein entre chat et chien »."))
    n, p = len(a), len(b)
    D = [[0] * (p + 1) for _ in range(n + 1)]
    for i in range(n + 1):
        D[i][0] = i
    for j in range(p + 1):
        D[0][j] = j
    for i in range(1, n + 1):
        for j in range(1, p + 1):
            D[i][j] = min(D[i - 1][j] + 1, D[i][j - 1] + 1, D[i - 1][j - 1] + (a[i - 1] != b[j - 1]))
    d = D[n][p]
    ops, top, bot = [], [], []
    i, j = n, p
    while i > 0 or j > 0:
        if i > 0 and j > 0 and D[i][j] == D[i - 1][j - 1] + (a[i - 1] != b[j - 1]):
            if a[i - 1] != b[j - 1]:
                ops.append(T("remplacer « %(x)s » par « %(y)s »", x=a[i - 1], y=b[j - 1]))
            top.append(a[i - 1])
            bot.append(b[j - 1])
            i, j = i - 1, j - 1
        elif i > 0 and D[i][j] == D[i - 1][j] + 1:
            ops.append(T("supprimer « %(x)s »", x=a[i - 1]))
            top.append(a[i - 1])
            bot.append("-")
            i -= 1
        else:
            ops.append(T("insérer « %(y)s »", y=b[j - 1]))
            top.append("-")
            bot.append(b[j - 1])
            j -= 1
    ops.reverse()
    top.reverse()
    bot.reverse()
    res.interpretation(rf"\text{{{T('distance de Levenshtein')}}}\left({_qt(a)},\ {_qt(b)}\right)",
                       f"{T('distance de Levenshtein')}({_quoted(a)}, {_quoted(b)})")
    res.add(T("Distance de Levenshtein"), item(latex=rf"d = {d}", text=f"d = {d}"), primary=True)
    fix = (lambda t: t.replace("« ", pick("« ", "“")).replace(" »", pick(" »", "”")))
    align = []
    if len(top) <= 24:
        cells = lambda row: " & ".join(r"\text{–}" if c == "-" else _code(c) for c in row)
        align = [item(latex=r"\begin{array}{" + "c" * len(top) + "}" + cells(top) + r" \\ " + cells(bot) + r"\end{array}",
                      text=" ".join(top) + " / " + " ".join(bot), caption=T("alignement (– : trou)"))]
    res.add(T("Opérations"), align + ([note(fix(o)) for o in ops] or [note(T("Aucune : les deux textes sont identiques."))]))
    if n <= 12 and p <= 12:
        head = r"& & " + " & ".join(_code(c) for c in b) + r" \\ \hline "
        body = []
        for i in range(n + 1):
            body.append((_code(a[i - 1]) if i else "") + " & " + " & ".join(str(D[i][j]) for j in range(p + 1)))
        res.add(T("Matrice des distances"), item(latex=r"\begin{array}{c|" + "c" * (p + 1) + "}" + head + r" \\ ".join(body) + r"\end{array}",
                                                 text=pick(" ; ", "; ").join(" ".join(str(x) for x in row) for row in D),
                                                 caption=T("D(i, j) = min(D(i−1, j) + 1, D(i, j−1) + 1, D(i−1, j−1) + [aᵢ ≠ bⱼ])")))
    sim = 1 - d / max(n, p)
    other = [note(T("Similarité : 1 − d / max(|a|, |b|) = %(s)s.", s=f"{sim:.4g}"))]
    if n == p:
        ham = sum(x != y for x, y in zip(a, b))
        other.append(note(T("Même longueur : distance de Hamming (substitutions seules) = %(h)s.", h=ham)))
    other.append(note(T("Chaque insertion, suppression ou substitution d'un caractère coûte 1.")))
    res.add(T("Remarques"), other)
    return True


_MORSE = {"A": ".-", "B": "-...", "C": "-.-.", "D": "-..", "E": ".", "F": "..-.", "G": "--.", "H": "....", "I": "..", "J": ".---",
          "K": "-.-", "L": ".-..", "M": "--", "N": "-.", "O": "---", "P": ".--.", "Q": "--.-", "R": ".-.", "S": "...", "T": "-",
          "U": "..-", "V": "...-", "W": ".--", "X": "-..-", "Y": "-.--", "Z": "--..", "0": "-----", "1": ".----", "2": "..---",
          "3": "...--", "4": "....-", "5": ".....", "6": "-....", "7": "--...", "8": "---..", "9": "----.", ".": ".-.-.-",
          ",": "--..--", "?": "..--..", "'": ".----.", "!": "-.-.--", "/": "-..-.", "(": "-.--.", ")": "-.--.-", "&": ".-...",
          ":": "---...", ";": "-.-.-.", "=": "-...-", "+": ".-.-.", "-": "-....-", "_": "..--.-", '"': ".-..-.", "@": ".--.-.",
          "É": "..-..", "À": ".--.-", "È": ".-..-", "Ç": "-.-.."}
_DEMORSE = {v: k for k, v in _MORSE.items()}


def _morse(q, low, res):
    if "morse" not in low:
        return False
    s = q.strip()
    dec = (re.match(r"^(?:d[eé]coder|traduire|lire|decode|translate)\s+(?:le\s+|du\s+|the\s+|this\s+)?(?:code\s+)?morse(?:\s+code)?\s*:?\s*(.+)$", s, re.I)
           or re.match(r"^(?:le\s+)?(?:code\s+)?morse\s+(?:vers\s+(?:le\s+)?texte|to\s+text|en\s+texte|decode|d[eé]cod[eé])\s*:?\s*(.+)$", s, re.I)
           # "morse code ... --- ...", « code morse : -.-. »: only dots, dashes and separators follow
           or re.match(r"^(?:the\s+|le\s+)?(?:code\s+)?morse(?:\s+code)?\s*:?\s*([.\-·•−–—_/|][.\-·•−–—_/|\s]*)$", s, re.I))
    enc = (re.match(r"^(?:le\s+)?(?:code\s+)?morse\s+(?:de|du\s+mot|du\s+texte|d'|pour)\s*(.+)$", s, re.I)
           or re.match(r"^(?:the\s+)?morse(?:\s+code)?\s+(?:for|of)\s+(?:the\s+word\s+)?(.+)$", s, re.I)
           or re.match(r"^(?:traduire|[eé]crire|coder|encoder|translate|convert|write|encode)?\s*(.+?)\s+(?:en|in|into|to)\s+(?:code\s+)?morse(?:\s+code)?$", s, re.I))
    if dec:
        return _morse_decode(res, dec.group(1))
    if enc:
        text = _payload(enc.group(1))
        if re.fullmatch(r"[.\-·•−–—_/|\s]+", text):
            return _morse_decode(res, text)
        return _morse_encode(res, text)
    return False


def _morse_encode(res, text):
    if not text:
        return False
    words, skipped = [], []
    for w in text.upper().split():
        codes = []
        for c in w:
            k = c if c in _MORSE else strip_accents(c)
            if k in _MORSE:
                codes.append((c, _MORSE[k]))
            else:
                skipped.append(c)
        if codes:
            words.append(codes)
    if not words:
        raise ParseError(T("Aucun caractère codable en Morse dans « %(t)s ».", t=text))
    out = " / ".join(" ".join(c for _, c in w) for w in words)
    res.interpretation(rf"\text{{{T('code Morse de')}}}\ {_qt(text)}", f"{T('code Morse de')} {_quoted(text)}")
    it = item(latex=_code(out), text=out)
    if len(out) > 36:
        lines, cur = [], []
        for w in out.split(" / "):
            if cur and len(" / ".join(cur + [w])) > 30:
                lines.append(" / ".join(cur) + " /")
                cur = []
            cur.append(w)
        lines.append(" / ".join(cur))
        it["narrow"] = r"\begin{array}{l}" + r" \\ ".join(_code(x) for x in lines) + r"\end{array}"
    res.add(T("Code Morse"), it, primary=True)
    pairs = [(c, code) for w in words for c, code in w]
    seen, uniq = set(), []
    for c, code in pairs:
        if c not in seen:
            seen.add(c)
            uniq.append((c, code))
    if len(uniq) <= 16:
        res.add(T("Lettre par lettre"), item(latex=r"\begin{array}{c|l}" + r" \\ ".join(rf"{_code(c)} & {_code(code)}" for c, code in uniq) + r"\end{array}",
                                             text=pick(" ; ", "; ").join(f"{c} {code}" for c, code in uniq)))
    units = sum(sum(1 if x == "." else 3 for x in code) + len(code) - 1 for w in words for _, code in w) + \
        3 * sum(len(w) - 1 for w in words) + 7 * (len(words) - 1)
    notes = [note(T("Lettres séparées par une espace, mots par « / ». Durées : point = 1 unité, trait = 3, entre signes 1, entre lettres 3, entre mots 7 "
                    "(ici %(u)s unités).", u=units).replace("« ", pick("« ", "“")).replace(" »", pick(" »", "”")))]
    if skipped:
        notes.append(note(T("Caractères ignorés (sans code Morse)") + colon() + " ".join(dict.fromkeys(skipped))))
    res.add(T("Remarques"), notes)
    return True


def _morse_decode(res, text):
    t = text.strip().strip(_Q).strip()
    t = re.sub(r"[·•]", ".", t)
    t = re.sub(r"[−–—_]", "-", t)
    t = re.sub(r"\s*[/|]\s*", " / ", t)
    if not t or not re.fullmatch(r"[.\- /]+", t):
        raise ParseError(T("Le Morse s'écrit avec des points et des traits, lettres séparées par des espaces et mots par « / »."))
    words = []
    unknown = []
    for w in t.split(" / "):
        letters = []
        for code in w.split():
            c = _DEMORSE.get(code)
            if c is None:
                unknown.append(code)
                c = "?"
            letters.append((code, c))
        if letters:
            words.append(letters)
    out = " ".join("".join(c for _, c in w) for w in words)
    res.interpretation(rf"\text{{{T('décodage Morse de')}}}\ {_code(t)}", f"{T('décodage Morse de')} {t}")
    res.add(T("Texte"), item(latex=_code(out), text=out), primary=True)
    uniq = list(dict.fromkeys((code, c) for w in words for code, c in w))
    if len(uniq) <= 16:
        res.add(T("Signe par signe"), item(latex=r"\begin{array}{l|c}" + r" \\ ".join(rf"{_code(code)} & {_code(c)}" for code, c in uniq) + r"\end{array}",
                                           text=pick(" ; ", "; ").join(f"{code} {c}" for code, c in uniq)))
    if unknown:
        res.add(T("Remarques"), note(T("Codes inconnus, remplacés par « ? »") + colon() + " ".join(dict.fromkeys(unknown))))
    return True


def _letter_frequency(q, low, res):
    s = q.strip().rstrip(" ?")
    m = (re.match(r"^(?:la\s+|les\s+)?(?:fr[eé]quences?|occurrences?|nombre\s+d'occurrences|r[eé]partition|distribution)\s+(?:des\s+)?(?:lettres|caract[eè]res)\s+"
                  r"(?:de|du\s+mot|du\s+texte|dans|d')\s*(.+)$", s, re.I)
         or re.match(r"^(?:the\s+)?(?:letter|character|char)\s+(?:frequency|frequencies|counts|occurrences|distribution)\s+(?:of|in|for)\s+(.+)$", s, re.I)
         or re.match(r"^(?:the\s+)?(?:frequency|frequencies|occurrences?)\s+of\s+(?:the\s+)?(?:letters|characters)\s+(?:in|of)\s+(.+)$", s, re.I))
    if not m:
        return False
    text = _payload(m.group(1))
    from collections import Counter
    letters = [strip_accents(c.lower()) for c in text if c.isalpha()]
    if not letters:
        return False
    cnt = Counter(letters)
    ranked = sorted(cnt.items(), key=lambda kv: (-kv[1], kv[0]))
    total = len(letters)
    res.interpretation(rf"\text{{{T('fréquence des lettres de')}}}\ {_qt(text if len(text) <= 50 else text[:47] + '...')}",
                       f"{T('fréquence des lettres de')} {_quoted(text)}")
    compact = pick(" ; ", ", ").join(f"{k}{colon().strip() if pick('fr', 'en') == 'en' else ' :'} {v}" for k, v in ranked[:12])
    res.add(T("Occurrences"), note(compact), primary=True)
    rows = [rf"{_code(k)} & {v} & {100 * v / total:.1f}\,\%" for k, v in ranked[:26]]
    res.add(T("Table"), item(latex=r"\begin{array}{c|r|r}" + rf"\text{{{T('lettre')}}} & \text{{{T('effectif')}}} & \text{{{T('fréquence')}}} \\ \hline "
                             + r" \\ ".join(rows) + r"\end{array}",
                             text=pick(" ; ", "; ").join(f"{k} {v} ({100 * v / total:.1f} %)" for k, v in ranked[:26]),
                             caption=T("%(n)s lettres, %(d)s distinctes (accents et casse ignorés)", n=total, d=len(cnt))))
    import math as _m
    H = -sum(v / total * _m.log2(v / total) for v in cnt.values())
    res.add(T("Entropie"), note(T("Entropie de Shannon des lettres : %(h)s bit(s) par lettre.", h=f"{H:.4g}")))
    return True


def _soundex(q, low, res):
    m = (re.match(r"^(?:le\s+)?(?:code\s+)?soundex\s+(?:de|of|for|d'|du\s+nom)\s*(.+)$", q.strip().rstrip(" ?"), re.I)
         or re.match(r"^(.+?)\s+(?:en|in|to)\s+soundex$", q.strip().rstrip(" ?"), re.I)
         or re.match(r"^soundex\s*\(\s*(.+?)\s*\)$", q.strip(), re.I))
    if not m:
        return False
    name = _payload(m.group(1))
    word = re.sub(r"[^A-Z]", "", strip_accents(name).upper())
    if not word:
        raise ParseError(T("Donnez un nom écrit en lettres, par ex. « Soundex de Robert »."))
    codes = {**dict.fromkeys("BFPV", "1"), **dict.fromkeys("CGJKQSXZ", "2"), **dict.fromkeys("DT", "3"), "L": "4",
             **dict.fromkeys("MN", "5"), "R": "6"}
    digits = []
    prev = codes.get(word[0], "")
    for c in word[1:]:
        d = codes.get(c, "")
        if c in "HW":
            continue                         # H and W do not separate equal codes
        if d and d != prev:
            digits.append(d)
        prev = d
    code = (word[0] + "".join(digits) + "000")[:4]
    res.interpretation(rf"\text{{Soundex}}\left({_qt(name)}\right)", f"Soundex({_quoted(name)})")
    res.add(T("Code Soundex"), item(latex=_code(code), text=code), primary=True)
    trans = " ".join(f"{c}→{codes.get(c, '·')}" for c in word[1:12])
    trans_tex = (r"\begin{array}{" + "c" * len(word[1:12]) + "}" + " & ".join(_code(c) for c in word[1:12]) + r" \\ "
                 + " & ".join(codes.get(c, r"\cdot") for c in word[1:12]) + r"\end{array}")
    res.add(T("Méthode"), [note(T("On garde la première lettre (%(f)s), puis on code les suivantes : B F P V → 1 ; C G J K Q S X Z → 2 ; D T → 3 ; L → 4 ; "
                                  "M N → 5 ; R → 6 ; voyelles, H, W, Y ignorées.", f=word[0]).replace(" ; ", pick(" ; ", "; "))),
                           item(latex=trans_tex, text=trans, caption=T("lettre → chiffre (· : ignorée)")),
                           note(T("Deux chiffres identiques voisins (même séparés par H ou W) n'en font qu'un ; on complète par des 0 jusqu'à 4 signes."))])
    res.add(T("Remarque"), note(T("Soundex américain, conçu pour les noms anglais : Robert et Rupert donnent tous deux R163.")))
    return True


def _case_change(q, low, res):
    s = q.strip().rstrip(" ?")
    m = (re.match(r"^(?:mettre\s+|[eé]crire\s+|convertir\s+)?(.+?)\s+en\s+(majuscules|minuscules|capitales)$", s, re.I)
         or re.match(r"^(?:convert\s+|write\s+)?(.+?)\s+(?:in|to)\s+(upper\s*case|lower\s*case|capitals|title\s+case|all\s+caps)$", s, re.I))
    if not m:
        return False
    text = _payload(m.group(1))
    if not text or not any(c.isalpha() for c in text):
        return False
    mode = m.group(2).lower().replace(" ", "")
    out = (text.upper() if mode in ("majuscules", "capitales", "uppercase", "capitals", "allcaps") else
           text.lower() if mode in ("minuscules", "lowercase") else text.title())
    word = pick("en", "in")
    res.interpretation(rf"{_qt(text)}\ \text{{{word} {m.group(2)}}}", f"{_quoted(text)} {word} {m.group(2)}")
    res.add(T("Résultat"), item(latex=_code(out), text=out), primary=True)
    return True


# ================================================================== colours

_CSS = {
    "aliceblue": "F0F8FF", "antiquewhite": "FAEBD7", "aqua": "00FFFF", "aquamarine": "7FFFD4", "azure": "F0FFFF", "beige": "F5F5DC",
    "bisque": "FFE4C4", "black": "000000", "blanchedalmond": "FFEBCD", "blue": "0000FF", "blueviolet": "8A2BE2", "brown": "A52A2A",
    "burlywood": "DEB887", "cadetblue": "5F9EA0", "chartreuse": "7FFF00", "chocolate": "D2691E", "coral": "FF7F50",
    "cornflowerblue": "6495ED", "cornsilk": "FFF8DC", "crimson": "DC143C", "cyan": "00FFFF", "darkblue": "00008B", "darkcyan": "008B8B",
    "darkgoldenrod": "B8860B", "darkgray": "A9A9A9", "darkgreen": "006400", "darkgrey": "A9A9A9", "darkkhaki": "BDB76B",
    "darkmagenta": "8B008B", "darkolivegreen": "556B2F", "darkorange": "FF8C00", "darkorchid": "9932CC", "darkred": "8B0000",
    "darksalmon": "E9967A", "darkseagreen": "8FBC8F", "darkslateblue": "483D8B", "darkslategray": "2F4F4F", "darkslategrey": "2F4F4F",
    "darkturquoise": "00CED1", "darkviolet": "9400D3", "deeppink": "FF1493", "deepskyblue": "00BFFF", "dimgray": "696969",
    "dimgrey": "696969", "dodgerblue": "1E90FF", "firebrick": "B22222", "floralwhite": "FFFAF0", "forestgreen": "228B22",
    "fuchsia": "FF00FF", "gainsboro": "DCDCDC", "ghostwhite": "F8F8FF", "gold": "FFD700", "goldenrod": "DAA520", "gray": "808080",
    "green": "008000", "greenyellow": "ADFF2F", "grey": "808080", "honeydew": "F0FFF0", "hotpink": "FF69B4", "indianred": "CD5C5C",
    "indigo": "4B0082", "ivory": "FFFFF0", "khaki": "F0E68C", "lavender": "E6E6FA", "lavenderblush": "FFF0F5", "lawngreen": "7CFC00",
    "lemonchiffon": "FFFACD", "lightblue": "ADD8E6", "lightcoral": "F08080", "lightcyan": "E0FFFF", "lightgoldenrodyellow": "FAFAD2",
    "lightgray": "D3D3D3", "lightgreen": "90EE90", "lightgrey": "D3D3D3", "lightpink": "FFB6C1", "lightsalmon": "FFA07A",
    "lightseagreen": "20B2AA", "lightskyblue": "87CEFA", "lightslategray": "778899", "lightslategrey": "778899",
    "lightsteelblue": "B0C4DE", "lightyellow": "FFFFE0", "lime": "00FF00", "limegreen": "32CD32", "linen": "FAF0E6",
    "magenta": "FF00FF", "maroon": "800000", "mediumaquamarine": "66CDAA", "mediumblue": "0000CD", "mediumorchid": "BA55D3",
    "mediumpurple": "9370DB", "mediumseagreen": "3CB371", "mediumslateblue": "7B68EE", "mediumspringgreen": "00FA9A",
    "mediumturquoise": "48D1CC", "mediumvioletred": "C71585", "midnightblue": "191970", "mintcream": "F5FFFA", "mistyrose": "FFE4E1",
    "moccasin": "FFE4B5", "navajowhite": "FFDEAD", "navy": "000080", "oldlace": "FDF5E6", "olive": "808000", "olivedrab": "6B8E23",
    "orange": "FFA500", "orangered": "FF4500", "orchid": "DA70D6", "palegoldenrod": "EEE8AA", "palegreen": "98FB98",
    "paleturquoise": "AFEEEE", "palevioletred": "DB7093", "papayawhip": "FFEFD5", "peachpuff": "FFDAB9", "peru": "CD853F",
    "pink": "FFC0CB", "plum": "DDA0DD", "powderblue": "B0E0E6", "purple": "800080", "rebeccapurple": "663399", "red": "FF0000",
    "rosybrown": "BC8F8F", "royalblue": "4169E1", "saddlebrown": "8B4513", "salmon": "FA8072", "sandybrown": "F4A460",
    "seagreen": "2E8B57", "seashell": "FFF5EE", "sienna": "A0522D", "silver": "C0C0C0", "skyblue": "87CEEB", "slateblue": "6A5ACD",
    "slategray": "708090", "slategrey": "708090", "snow": "FFFAFA", "springgreen": "00FF7F", "steelblue": "4682B4", "tan": "D2B48C",
    "teal": "008080", "thistle": "D8BFD8", "tomato": "FF6347", "turquoise": "40E0D0", "violet": "EE82EE", "wheat": "F5DEB3",
    "white": "FFFFFF", "whitesmoke": "F5F5F5", "yellow": "FFFF00", "yellowgreen": "9ACD32",
}
_FR_COLOURS = {"blanc": "white", "blanche": "white", "noir": "black", "noire": "black", "rouge": "red", "vert": "lime", "verte": "lime",
               "bleu": "blue", "bleue": "blue", "jaune": "yellow", "gris": "gray", "grise": "gray", "violet": "purple",
               "violette": "purple", "rose": "pink", "marron": "brown", "orange": "orange", "cyan": "cyan", "magenta": "magenta",
               "turquoise": "turquoise", "argent": "silver", "or": "gold", "bleu marine": "navy", "olive": "olive"}
_EN_PLAIN = {"green": "lime"}     # plain "green" means #00FF00 to most people; CSS green (#008000) is given by name « css green »
_FORMATS = r"(rgb|rvb|hex(?:ad[eé]cimal)?|hsl|tsl|hsv|hsb|tsv|cmyk|cmjn|css)"
_COLOUR_LIT = (r"#[0-9a-f]{6}\b|#[0-9a-f]{3}\b|\b(?:rgba?|rvb)\s*\(\s*\d|\b(?:hsla?|tsl)\s*\(|\b(?:hsv|hsb|tsv)\s*\(|\b(?:cmyk|cmjn)\s*\(|"
               r"\b(?:rgb|rvb)\s+\d{1,3}[\s,]+\d{1,3}[\s,]+\d{1,3}")


def _parse_colour(s, bare=False):
    """A colour from text -> ((r, g, b) ints, how it was written) or None; hex without « # » only if bare or announced."""
    t = s.strip().lower().strip(" .")
    t0 = t
    t = re.sub(r"^(?:la\s+|le\s+|the\s+|une?\s+|a\s+)?(?:couleur|colou?r)\s+", "", t)
    t = re.sub(r"^(?:code\s+)?(?:hex(?:ad[eé]cimal)?|html)\s+", "", t)
    bare = bare or t != t0
    m = re.fullmatch(r"#?([0-9a-f]{6}|[0-9a-f]{3})", t)
    if m and (t.startswith("#") or bare):
        h = m.group(1)
        if len(h) == 3:
            h = "".join(c * 2 for c in h)
        return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)), "#" + h.upper()
    m = re.fullmatch(r"(?:rgba?|rvb)\s*\(?\s*(\d+(?:\.\d+)?%?)\s*[,\s]\s*(\d+(?:\.\d+)?%?)\s*[,\s]\s*(\d+(?:\.\d+)?%?)(?:\s*[,/]\s*[\d.]+%?)?\s*\)?", t)
    if m:
        vals = []
        for g in m.groups():
            v = float(g.rstrip("%")) * (2.55 if g.endswith("%") else 1)
            if v > 255.0001:
                raise ParseError(T("Composante RGB hors limites : %(v)s (de 0 à 255).", v=g))
            vals.append(int(round(v)))
        return tuple(vals), f"rgb({vals[0]}, {vals[1]}, {vals[2]})"
    m = re.fullmatch(r"(hsla?|tsl|hsv|hsb|tsv)\s*\(\s*(-?\d+(?:\.\d+)?)\s*(?:deg|°)?\s*[,\s]\s*(\d+(?:\.\d+)?)\s*%?\s*[,\s]\s*(\d+(?:\.\d+)?)\s*%?(?:\s*[,/]\s*[\d.]+%?)?\s*\)", t)
    if m:
        h, a, b = float(m.group(2)) % 360, float(m.group(3)) / 100, float(m.group(4)) / 100
        if a > 1 or b > 1:
            raise ParseError(T("Saturation et luminosité vont de 0 à 100 %."))
        rgb = _hsl_to_rgb(h, a, b) if m.group(1) in ("hsl", "hsla", "tsl") else _hsv_to_rgb(h, a, b)
        kind = "hsl" if m.group(1) in ("hsl", "hsla", "tsl") else "hsv"
        return tuple(int(round(255 * x)) for x in rgb), f"{kind}({_g(float(m.group(2)))}°, {_g(a * 100)} %, {_g(b * 100)} %)"
    m = re.fullmatch(r"(?:cmyk|cmjn)\s*\(\s*(\d+(?:\.\d+)?)\s*%?\s*,\s*(\d+(?:\.\d+)?)\s*%?\s*,\s*(\d+(?:\.\d+)?)\s*%?\s*,\s*(\d+(?:\.\d+)?)\s*%?\s*\)", t)
    if m:
        c, mg, y, k = (float(x) for x in m.groups())
        scale = 1 if max(c, mg, y, k) <= 1 and "%" not in t else 100
        c, mg, y, k = (x / scale for x in (c, mg, y, k))
        if max(c, mg, y, k) > 1:
            raise ParseError(T("Les composantes CMJN vont de 0 à 100 %."))
        return tuple(int(round(255 * (1 - x) * (1 - k))) for x in (c, mg, y)), f"cmyk({_g(c * 100)} %, {_g(mg * 100)} %, {_g(y * 100)} %, {_g(k * 100)} %)"
    name = re.sub(r"\s+", "", t)
    key = _FR_COLOURS.get(t) or _EN_PLAIN.get(t) or (name if name in _CSS else None)
    if key:
        h = _CSS[key]
        return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)), s.strip()
    return None


def _g(x):
    return f"{x:.1f}".rstrip("0").rstrip(".")


def _hsl_to_rgb(h, s, l):
    c = (1 - abs(2 * l - 1)) * s
    x = c * (1 - abs((h / 60) % 2 - 1))
    m = l - c / 2
    r, g, b = [(c, x, 0), (x, c, 0), (0, c, x), (0, x, c), (x, 0, c), (c, 0, x)][int(h // 60) % 6]
    return r + m, g + m, b + m


def _hsv_to_rgb(h, s, v):
    c = v * s
    x = c * (1 - abs((h / 60) % 2 - 1))
    m = v - c
    r, g, b = [(c, x, 0), (x, c, 0), (0, c, x), (0, x, c), (x, 0, c), (c, 0, x)][int(h // 60) % 6]
    return r + m, g + m, b + m


def _hue(r, g, b):
    mx, mn = max(r, g, b), min(r, g, b)
    d = mx - mn
    if d == 0:
        return 0.0
    if mx == r:
        h = ((g - b) / d) % 6
    elif mx == g:
        h = (b - r) / d + 2
    else:
        h = (r - g) / d + 4
    return 60 * h


def _to_hsl(rgb):
    r, g, b = (x / 255 for x in rgb)
    mx, mn = max(r, g, b), min(r, g, b)
    l = (mx + mn) / 2
    s = 0 if mx == mn else (mx - mn) / (1 - abs(2 * l - 1))
    return _hue(r, g, b), s, l


def _to_hsv(rgb):
    r, g, b = (x / 255 for x in rgb)
    mx, mn = max(r, g, b), min(r, g, b)
    return _hue(r, g, b), (0 if mx == 0 else (mx - mn) / mx), mx


def _to_cmyk(rgb):
    r, g, b = (x / 255 for x in rgb)
    k = 1 - max(r, g, b)
    if k >= 1:
        return 0, 0, 0, 1
    return (1 - r - k) / (1 - k), (1 - g - k) / (1 - k), (1 - b - k) / (1 - k), k


def _lin(c):
    c /= 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _luminance(rgb):
    r, g, b = (_lin(x) for x in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _oklab(rgb):
    r, g, b = (_lin(x) for x in rgb)
    l_ = (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b) ** (1 / 3)
    m_ = (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b) ** (1 / 3)
    s_ = (0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b) ** (1 / 3)
    return (0.2104542553 * l_ + 0.7936177850 * m_ - 0.0040720468 * s_, 1.9779984951 * l_ - 2.4285922050 * m_ + 0.4505937099 * s_,
            0.0259040371 * l_ + 0.7827717662 * m_ - 0.8086757660 * s_)


def _nearest_css(rgb):
    lab = _oklab(rgb)
    best = None
    for name, h in _CSS.items():
        if name.endswith("grey") or name == "aqua" or name == "fuchsia":
            continue
        c = (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
        d = math.dist(lab, _oklab(c))
        if best is None or d < best[0]:
            best = (d, name, h)
    return best


def _hex(rgb):
    return "#" + "".join(f"{max(0, min(255, int(round(x)))):02X}" for x in rgb)


def _swatch(rgb, w="2.6em"):
    """A colour sample with a thin grey frame (visible for white on white)."""
    return rf"\fcolorbox{{999999}}{{{_hex(rgb)[1:]}}}{{$\rule{{0pt}}{{0.8em}}\hspace{{{w}}}$}}"


def _hsl_text(rgb):
    h, s, l = _to_hsl(rgb)
    return f"hsl({_g(h)}°, {_g(100 * s)} %, {_g(100 * l)} %)".replace(" %", pick(" %", "%"))


def _hsv_text(rgb):
    h, s, v = _to_hsv(rgb)
    return f"hsv({_g(h)}°, {_g(100 * s)} %, {_g(100 * v)} %)".replace(" %", pick(" %", "%"))


def _cmyk_text(rgb):
    return pick("cmjn", "cmyk") + "(" + ", ".join(f"{_g(100 * x)}{pick(' %', '%')}" for x in _to_cmyk(rgb)) + ")"


def _rgb_text(rgb):
    return f"rgb({rgb[0]}, {rgb[1]}, {rgb[2]})"


def _ltx(s):
    return s.replace("%", r"\%").replace("°", r"^\circ")


def _colour(q, low, res):
    s = q.strip().rstrip(" ?")
    has_lit = re.search(_COLOUR_LIT, low)
    cue = re.search(r"couleur|colou?r|contraste|contrast|compl[eé]mentaire|complementary|m[eé]lange|\bmix\b|\brgb\b|\brvb\b|\bhsl\b|\bhsv\b|"
                    r"\bcmyk\b|\bcmjn\b|\bwcag\b|\bhex\b|teinte|\bhue\b", low)
    if not has_lit and not cue:
        return False
    # contrast of two colours
    mc = (re.match(r"^(?:le\s+|the\s+)?(?:rapport\s+de\s+|ratio\s+de\s+|taux\s+de\s+)?contraste(?:\s+wcag)?\s+(?:entre\s+|de\s+)?(.+?)\s+(?:et|sur|avec|,)\s+(.+)$", s, re.I)
          or re.match(r"^(?:the\s+)?(?:wcag\s+)?contrast(?:\s+ratio)?\s+(?:between\s+|of\s+)?(.+?)\s+(?:and|on|against|with|vs\.?|,)\s+(.+)$", s, re.I))
    if mc:
        a, b = _parse_colour(mc.group(1)), _parse_colour(mc.group(2))
        if a and b:
            return _contrast(res, a, b)
        return False
    mm = (re.match(r"^(?:le\s+|the\s+)?(?:m[eé]lange|mix(?:ture)?|moyenne|average)\s+(?:de\s+|of\s+|entre\s+|between\s+)?(.+?)\s+(?:et|and|avec|with|,)\s+(.+)$", s, re.I))
    if mm:
        a, b = _parse_colour(mm.group(1)), _parse_colour(mm.group(2))
        if a and b:
            return _mix(res, a, b)
        return False
    mcomp = (re.match(r"^(?:la\s+|the\s+)?(?:couleur\s+)?compl[eé]mentaire\s+(?:de\s+|du\s+|d')?(.+)$", s, re.I)
             or re.match(r"^(?:the\s+)?complement(?:ary)?(?:\s+colou?r)?\s+(?:of\s+|for\s+|to\s+)?(.+)$", s, re.I)
             or re.match(r"^(.+?)\s+(?:compl[eé]mentaire|complement(?:ary)?(?:\s+colou?r)?)$", s, re.I))
    if mcomp:
        a = _parse_colour(mcomp.group(1))
        if a:
            return _complementary(res, a)
        return False
    # conversion « X en RGB », "X to HSL", or a colour card
    mt = (re.match(rf"^(?:convertir\s+|convert\s+)?(.+?)\s+(?:en|to|in|into|vers)\s+(?:code\s+|notation\s+)?{_FORMATS}$", s, re.I)
          or re.match(rf"^(?:le\s+|la\s+|the\s+)?(?:code\s+|valeur\s+|value\s+|notation\s+)?{_FORMATS}\s+(?:de|du|of|for|d')\s*(.+)$", s, re.I))
    if mt:
        g = mt.groups()
        fmt_tok, text = (g[1], g[0]) if re.fullmatch(_FORMATS, g[1], re.I) else (g[0], g[1])
        col = _parse_colour(text, bare=_fmt_key(fmt_tok.lower()) != "hex")
        if not col:
            return False
        return _colour_card(res, col, fmt_tok.lower())
    if has_lit or re.match(r"^(?:la\s+|the\s+)?(?:couleur|colou?r)\s+", s, re.I):
        col = _parse_colour(s)
        if col:
            return _colour_card(res, col, None)
    return False


def _fmt_key(tok):
    if tok is None:
        return None
    if tok.startswith("hex") or tok == "css":
        return "hex"
    if tok in ("rgb", "rvb"):
        return "rgb"
    if tok in ("hsl", "tsl"):
        return "hsl"
    if tok in ("hsv", "hsb", "tsv"):
        return "hsv"
    return "cmyk"


def _colour_card(res, col, fmt_tok):
    rgb, shown = col
    key = _fmt_key(fmt_tok)
    res.interpretation(rf"{_swatch(rgb)}\ \ {_code(shown)}", shown)
    vals = {"hex": _hex(rgb), "rgb": _rgb_text(rgb), "hsl": _hsl_text(rgb), "hsv": _hsv_text(rgb), "cmyk": _cmyk_text(rgb)}
    names = {"hex": T("Hexadécimal"), "rgb": "RGB", "hsl": pick("HSL (TSL)", "HSL"), "hsv": pick("HSV (TSV)", "HSV"), "cmyk": pick("CMJN", "CMYK")}
    k = key or ("rgb" if shown.startswith("#") else "hex")
    res.add(names[k], item(latex=_code(vals[k]), text=vals[k]), primary=True)
    pairs = [(names[x], _code(vals[x])) for x in ("hex", "rgb", "hsl", "hsv", "cmyk")]
    r, g, b = rgb
    pc = pick(" %", "%")
    pairs.insert(2, (T("RGB en %"), _ltx(f"{_g(r / 2.55)}{pc}, {_g(g / 2.55)}{pc}, {_g(b / 2.55)}{pc}")))
    L = _luminance(rgb)
    pairs.append((T("luminance relative"), f"{L:.4f}".rstrip("0").rstrip(".") if L else "0"))
    tpairs = [(a, re.sub(r"\\texttt\{(.*)\}", r"\1", v).replace(r"\ ", " ").replace(r"\%", "%").replace(r"\#", "#")) for a, v in pairs]
    res.add(T("Formats"), _table_item(pairs, tpairs))
    method = _conversion_steps(rgb, k)
    if method:
        res.add(T("Conversion"), method)
    d, name, h = _nearest_css(rgb)
    hx = (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
    res.add(T("Nom CSS le plus proche"), item(latex=rf"{_swatch(hx, '1.6em')}\ \texttt{{{name}}}\ (\texttt{{\#{h}}})",
                                              text=f"{name} (#{h})", caption=(T("couleur nommée exacte") if d < 1e-6 else
                                                                              T("écart perceptuel ΔE (OKLab) ≈ %(d)s", d=f"{100 * d:.1f}"))))
    _harmonies(res, rgb)
    return True


def _conversion_steps(rgb, k):
    r, g, b = rgb
    R, G, B = r / 255, g / 255, b / 255
    mx, mn = max(R, G, B), min(R, G, B)
    f = lambda x: f"{x:.4g}"
    if k == "hsl":
        h, s, l = _to_hsl(rgb)
        lines = [(rf"R' = {f(R)},\ G' = {f(G)},\ B' = {f(B)}", f"R' = {f(R)}, G' = {f(G)}, B' = {f(B)}"),
                 (rf"L = \frac{{\max + \min}}{{2}} = \frac{{{f(mx)} + {f(mn)}}}{{2}} = {f(l)}", f"L = (max + min)/2 = {f(l)}"),
                 (rf"S = \frac{{\max - \min}}{{1 - |2L - 1|}} = {f(s)}", f"S = (max − min)/(1 − |2L − 1|) = {f(s)}"),
                 (rf"H = {_g(h)}^\circ", f"H = {_g(h)}°")]
    elif k == "hsv":
        h, s, v = _to_hsv(rgb)
        lines = [(rf"R' = {f(R)},\ G' = {f(G)},\ B' = {f(B)}", f"R' = {f(R)}, G' = {f(G)}, B' = {f(B)}"),
                 (rf"V = \max = {f(v)}", f"V = max = {f(v)}"), (rf"S = \frac{{\max - \min}}{{\max}} = {f(s)}", f"S = (max − min)/max = {f(s)}"),
                 (rf"H = {_g(h)}^\circ", f"H = {_g(h)}°")]
    elif k == "cmyk":
        c, m, y, kk = _to_cmyk(rgb)
        lines = [(rf"K = 1 - \max(R', G', B') = {f(kk)}", f"K = 1 − max(R', G', B') = {f(kk)}"),
                 (rf"C = \frac{{1 - R' - K}}{{1 - K}} = {f(c)},\ M = {f(m)},\ {pick('J', 'Y')} = {f(y)}",
                  f"C = (1 − R' − K)/(1 − K) = {f(c)}, M = {f(m)}, {pick('J', 'Y')} = {f(y)}")]
    elif k == "rgb":
        lines = [(rf"\texttt{{{_hex(rgb)[1:3]}}}_{{16}} = {r},\ \texttt{{{_hex(rgb)[3:5]}}}_{{16}} = {g},\ \texttt{{{_hex(rgb)[5:7]}}}_{{16}} = {b}",
                  f"{_hex(rgb)[1:3]} = {r}, {_hex(rgb)[3:5]} = {g}, {_hex(rgb)[5:7]} = {b}")]
    else:
        lines = [(rf"{r} = \texttt{{{r:02X}}}_{{16}},\ {g} = \texttt{{{g:02X}}}_{{16}},\ {b} = \texttt{{{b:02X}}}_{{16}}",
                  f"{r} = {r:02X}, {g} = {g:02X}, {b} = {b:02X}")]
    out = [item(latex=a, text=t) for a, t in lines]
    if k == "hsl":
        out.append(note(T("H se lit sur le cercle des teintes : 0° rouge, 120° vert, 240° bleu, selon la composante maximale.")))
    if k == "cmyk":
        out.append(note(T("Conversion directe sans profil colorimétrique : une imprimerie utilisera un profil ICC (résultats différents).")))
    if k in ("rgb", "hex"):
        out.append(note(T("Chaque paire de chiffres hexadécimaux code une composante de 0 à 255 (rouge, vert, bleu).")))
    return out


def _harmonies(res, rgb):
    h, s, l = _to_hsl(rgb)
    if s < 0.02:
        return
    rows = []
    for label, shifts in ((T("complémentaire"), (180,)), (T("triadique"), (120, 240)), (T("analogues"), (-30, 30))):
        cols = [tuple(255 * x for x in _hsl_to_rgb((h + d) % 360, s, l)) for d in shifts]
        rows.append((label, cols))
    lat = r"\begin{array}{l|l}" + r" \\ ".join(rf"\text{{{lab}}} & " + r"\ ".join(rf"{_swatch(c, '1.4em')}\,\texttt{{\{_hex(c)}}}" for c in cols)
                                                for lab, cols in rows) + r"\end{array}"
    txt_ = pick(" ; ", "; ").join(f"{lab}{colon()}{', '.join(_hex(c) for c in cols)}" for lab, cols in rows)
    it = item(latex=lat, text=txt_, caption=T("rotations de la teinte à saturation et luminosité constantes"))
    it["narrow"] = r"\begin{array}{l}" + r" \\ ".join(rf"\text{{{lab}}} \\ \quad " + r"\ ".join(rf"{_swatch(c, '1.4em')}\,\texttt{{\{_hex(c)}}}" for c in cols)
                                                       for lab, cols in rows) + r"\end{array}"
    res.add(T("Harmonies"), it)


def _contrast(res, a, b):
    (ra, sa), (rb, sb) = a, b
    La, Lb = _luminance(ra), _luminance(rb)
    hi, lo = max(La, Lb), min(La, Lb)
    ratio = (hi + 0.05) / (lo + 0.05)
    it = item(latex=rf"\text{{{T('contraste entre')}}}\ {_swatch(ra, '1.4em')}\,{_code(sa)}\ \text{{{T('et')}}}\ {_swatch(rb, '1.4em')}\,{_code(sb)}",
              text=f"{T('contraste entre')} {sa} {T('et')} {sb}")
    it["narrow"] = (r"\begin{array}{l}" + rf"\text{{{T('contraste entre')}}}\ {_swatch(ra, '1.4em')}\,{_code(sa)} \\ \text{{{T('et')}}}\ "
                    rf"{_swatch(rb, '1.4em')}\,{_code(sb)}" + r"\end{array}")
    res.add(T("Interprétation"), it)
    rt = f"{math.floor(ratio * 100) / 100:.2f}".rstrip("0").rstrip(".")
    res.add(T("Rapport de contraste"), item(latex=rf"{rt} : 1".replace(".", "{.}"), text=f"{rt}:1"), primary=True)
    checks = [(T("AA, texte normal"), 4.5), (T("AA, grand texte (≥ 18 pt ou 14 pt gras)"), 3), (T("AAA, texte normal"), 7),
              (T("AAA, grand texte"), 4.5), (T("composants d'interface, graphiques"), 3)]
    rows = [(lab, rf"\ge {thr:g} : 1 & " + (r"\text{" + T("conforme") + r"}\ \checkmark" if ratio >= thr else r"\text{" + T("non conforme") + r"}\ \times"))
            for lab, thr in checks]
    tab = item(latex=r"\begin{array}{l|l|l}" + r" \\ ".join(rf"\text{{{lab}}} & {v}" for lab, v in rows) + r"\end{array}",
               text=pick(" ; ", "; ").join(f"{lab}{colon()}{'✓' if ratio >= thr else '✗'} (≥ {thr:g}:1)" for lab, thr in checks),
               caption=T("seuils WCAG 2.1"))
    short = [(T("AA, texte normal"), 4.5), (T("AA, grand texte"), 3), (T("AAA, texte normal"), 7), (T("AAA, grand texte"), 4.5),
             (T("interface, graphiques"), 3)]
    tab["narrow"] = (r"\begin{array}{l|l}" + r" \\ ".join(rf"\text{{{lab}}} & " + (r"\checkmark" if ratio >= thr else r"\times") for lab, thr in short)
                     + r"\end{array}")
    res.add(T("Conformité WCAG"), tab)
    fg, bg = (ra, rb) if La <= Lb else (rb, ra)
    res.add(T("Exemple"), item(latex=rf"\colorbox{{{_hex(bg)}}}{{\textcolor{{{_hex(fg)}}}{{\text{{{T('Texte d’exemple')} Aa}}}}}}",
                               text=f"{T('Texte d’exemple')} ({_hex(fg)} / {_hex(bg)})"))
    res.add(T("Calcul"), [item(latex=rf"L_1 = {hi:.4f},\quad L_2 = {lo:.4f}", text=f"L1 = {hi:.4f}, L2 = {lo:.4f}",
                               caption=T("luminances relatives : 0,2126 R + 0,7152 G + 0,0722 B sur les composantes linéarisées").replace("0,", pick("0,", "0."))),
                          item(latex=rf"\frac{{L_1 + 0.05}}{{L_2 + 0.05}} = \frac{{{hi + 0.05:.4f}}}{{{lo + 0.05:.4f}}} \approx {ratio:.3f}",
                               text=f"(L1 + 0.05)/(L2 + 0.05) ≈ {ratio:.3f}")])
    return True


# painter's (RYB) wheel: RGB hue -> RYB hue, piecewise linear (red 0, orange 60, yellow 120, green 180, blue 240, violet 300)
_RGB_RYB = [(0, 0), (30, 60), (60, 120), (120, 180), (240, 240), (280, 300), (360, 360)]


def _hue_map(h, pairs):
    h %= 360
    for (x0, y0), (x1, y1) in zip(pairs, pairs[1:]):
        if x0 <= h <= x1:
            return y0 + (y1 - y0) * (h - x0) / (x1 - x0)
    return h


def _paint_mix(ra, rb):
    """Two paints mixed in equal parts, on the painter's colour wheel: hues average on the RYB circle (blue + yellow = green),
    saturation drops as the hues move apart (complementary paints give a grey-brown), the mixture darkens a little."""
    (h1, s1, l1), (h2, s2, l2) = _to_hsl(ra), _to_hsl(rb)
    if s1 < 0.02 and s2 < 0.02:
        h, s = 0.0, 0.0
    elif s1 < 0.02 or s2 < 0.02:                       # a tint or a shade: keep the coloured paint's hue
        h, s = (h2, s2 / 2) if s1 < 0.02 else (h1, s1 / 2)
    else:
        y1, y2 = math.radians(_hue_map(h1, _RGB_RYB)), math.radians(_hue_map(h2, _RGB_RYB))
        x, y = math.cos(y1) + math.cos(y2), math.sin(y1) + math.sin(y2)
        gap = abs((math.degrees(y1 - y2) + 180) % 360 - 180)
        h = _hue_map(math.degrees(math.atan2(y, x)) % 360, [(b_, a_) for a_, b_ in _RGB_RYB]) if math.hypot(x, y) > 1e-9 else 0.0
        s = (s1 + s2) / 2 * max(0.0, math.cos(math.radians(gap / 2))) ** 0.5
    l = (l1 + l2) / 2 * (0.9 if (s1 >= 0.02 and s2 >= 0.02) else 1.0)
    return tuple(int(round(255 * v)) for v in _hsl_to_rgb(h, s, l))


def _mix(res, a, b):
    (ra, sa), (rb, sb) = a, b
    m = tuple((x + y) / 2 for x, y in zip(ra, rb))
    mi = tuple(int(round(x + 1e-9)) for x in m)
    paint = _paint_mix(ra, rb)
    named = not re.match(r"#|rgb|rvb|hs[lvb]|tsl|tsv|cmyk|cmjn", sa.lower()) and not re.match(r"#|rgb|rvb|hs[lvb]|tsl|tsv|cmyk|cmjn", sb.lower())
    res.interpretation(rf"\text{{{T('mélange de')}}}\ {_swatch(ra, '1.4em')}\,{_code(sa)}\ \text{{{T('et')}}}\ {_swatch(rb, '1.4em')}\,{_code(sb)}",
                       f"{T('mélange de')} {sa} {T('et')} {sb}")
    paint_pod = (T("Mélange de peintures (cercle chromatique du peintre)"),
                 item(latex=rf"{_swatch(paint)}\ \ {_code(_hex(paint))}", text=_hex(paint), caption=T("synthèse soustractive, modèle simplifié")))
    light_pod = (T("Mélange de lumières (moyenne RGB)"), item(latex=rf"{_swatch(mi)}\ \ {_code(_hex(mi))}", text=_hex(mi)))
    first, second = (paint_pod, light_pod) if named else (light_pod, paint_pod)
    res.add(first[0], first[1], primary=True)
    res.add(second[0], second[1])
    res.add(T("Calcul (moyenne RGB)"),
            item(latex=rf"\left(\tfrac{{{ra[0]} + {rb[0]}}}{{2}},\ \tfrac{{{ra[1]} + {rb[1]}}}{{2}},\ \tfrac{{{ra[2]} + {rb[2]}}}{{2}}\right) \approx {_ltx(_rgb_text(mi))[3:]}",
                 text=f"(({ra[0]} + {rb[0]})/2, ({ra[1]} + {rb[1]})/2, ({ra[2]} + {rb[2]})/2) ≈ {_rgb_text(mi)}"))
    res.add(T("Remarques"), [
        note(T("Lumières : moyenne des composantes sRGB à parts égales, comme en CSS color-mix().")),
        note(T("Peintures : teintes moyennées sur le cercle du peintre (rouge, jaune, bleu primaires : bleu + jaune = vert, rouge + jaune = orange, "
               "rouge + bleu = violet) ; deux couleurs opposées donnent un gris brunâtre. Résultat indicatif : les pigments réels varient."))])
    return True


def _complementary(res, a):
    rgb, shown = a
    h, s, l = _to_hsl(rgb)
    comp = tuple(int(round(255 * x)) for x in _hsl_to_rgb((h + 180) % 360, s, l))
    inv = tuple(255 - x for x in rgb)
    res.interpretation(rf"\text{{{T('complémentaire de')}}}\ {_swatch(rgb, '1.6em')}\,{_code(shown)}", f"{T('complémentaire de')} {shown}")
    res.add(T("Couleur complémentaire"), item(latex=rf"{_swatch(comp)}\ \ {_code(_hex(comp))}", text=_hex(comp),
                                              caption=T("teinte tournée de 180°")), primary=True)
    res.add(T("Calcul"), [item(latex=_ltx(rf"{_hsl_text(rgb)} \to {_hsl_text(comp)}"), text=f"{_hsl_text(rgb)} → {_hsl_text(comp)}",
                               caption=T("H + 180°, mêmes S et L")),
                          item(latex=_code(_rgb_text(comp)), text=_rgb_text(comp))])
    res.add(T("Couleur inverse (négatif)"), item(latex=rf"{_swatch(inv, '1.6em')}\ \ {_code(_hex(inv))}", text=_hex(inv),
                                                 caption=T("255 − chaque composante RGB")))
    return True


_SUBS = (_ip_in_net, _subnet, _ipv6, _char_codes, _base64, _hashes, _unix_time, _rate_or_size, _transfer_time, _url_code, _morse, _letter_frequency, _levenshtein,
         _anagram_check, _palindrome, _letter_count, _word_count, _reverse, _soundex, _case_change, _colour)


def handle_computing(q, res):
    low = q.lower()
    for sub in _SUBS:
        if sub(q, low, res):
            return True
    return False
