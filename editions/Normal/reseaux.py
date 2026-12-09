"""Read-only network/device lists and explicit, typed row actions."""
from dataclasses import dataclass
import re
import unicodedata

MAC = re.compile(r"(?:[0-9a-f]{2}:){5}[0-9a-f]{2}",re.I)

@dataclass(frozen=True)
class Entry:
    name: str
    address: str
    hint: str
    connected: bool

def safe_name(value):
    # SSIDs and device names are untrusted text, never markup or commands.
    return "".join(ch for ch in value if unicodedata.category(ch) not in {"Cc","Cf"})[:120]

def split_nmcli(line):
    parts=[""]
    escaped=False
    for ch in line:
        if escaped:
            parts[-1]+=ch
            escaped=False
        elif ch=="\\":
            escaped=True
        elif ch==":":
            parts.append("")
        else:
            parts[-1]+=ch
    return parts

def wifi_entries(data):
    unique={}
    for line in data.splitlines():
        fields=split_nmcli(line)
        if len(fields)!=5:
            continue
        active,ssid,address,signal,security=fields
        if not ssid or not MAC.fullmatch(address) or not re.fullmatch(r"[0-9]{1,3}",signal):
            continue
        signal=min(100,int(signal))
        connected=active in ("*","yes")
        secured=security not in ("","--")
        key=(ssid,secured)
        entry=Entry(safe_name(ssid) or "Réseau Wi-Fi",address,
                    f"{'Connecté' if connected else 'Protégé' if secured else 'Ouvert'} · {signal} %",connected)
        rank=(connected,signal)
        if key not in unique or rank>unique[key][0]:
            unique[key]=(rank,entry)
    return [entry for _,entry in sorted(unique.values(),key=lambda x:x[0],reverse=True)[:64]]

def bt_map(data):
    devices={}
    for line in data.splitlines():
        fields=line.split(maxsplit=2)
        if len(fields)==3 and fields[0]=="Device" and MAC.fullmatch(fields[1]):
            devices[fields[1].upper()]=safe_name(fields[2]) or fields[1]
    return devices

def bluetooth_entries(paired,connected):
    paired=bt_map(paired)
    connected=bt_map(connected)
    combined=paired | connected
    return [Entry(name,mac,"Connecté" if mac in connected else "Jumelé",mac in connected)
            for mac,name in sorted(combined.items(),key=lambda pair:(pair[0] not in connected,pair[1].casefold()))[:64]]

def listing(run,kind,command=None):
    """Hardware writes only originate from a clicked, validated list entry."""
    error=None
    scan=command==("refresh",)
    if command and command[0]=="select":
        entry=command[1]
        if MAC.fullmatch(entry.address):
            if kind=="wifi" and not entry.connected:
                if run("nmcli","--wait","12","device","wifi","connect",entry.address,timeout=14) is None:
                    error="Connexion impossible. Si un mot de passe est demandé, utilise Autres options."
            if kind=="bluetooth":
                verb="disconnect" if entry.connected else "connect"
                if run("bluetoothctl","--timeout","10",verb,entry.address,timeout=12) is None:
                    error="L’appareil n’a pas répondu. Vérifie qu’il est allumé et à portée."
    if kind=="wifi":
        answer=run("nmcli","radio","wifi")
        if answer=="disabled":
            return "Le Wi-Fi est désactivé.",[]
        raw=run("nmcli","--wait","8","-t","-e","yes","-f","IN-USE,SSID,BSSID,SIGNAL,SECURITY",
                "device","wifi","list","--rescan","yes" if scan else "no",timeout=10)
        if raw is None:
            return error or "Impossible de lire les réseaux via NetworkManager.",[]
        entries=wifi_entries(raw)
        return error or ("Sélectionne un réseau pour te connecter." if entries else
                         "Aucun réseau visible. Essaie Actualiser."),entries
    paired=run("bluetoothctl","devices","Paired")
    if paired is None:
        return error or "Liste des appareils indisponible via BlueZ.",[]
    connected=run("bluetoothctl","devices","Connected")
    if connected is None:
        return error or "Impossible de vérifier quels appareils sont connectés.",[]
    entries=bluetooth_entries(paired,connected)
    return error or ("Connecte ou déconnecte un appareil d’un clic." if entries else
                     "Aucun appareil jumelé. Choisis Ajouter un appareil."),entries
