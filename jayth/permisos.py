# Jayth · Copyright (C) 2026 Ing. Jeison Tuiran · Licencia GPL-3.0 (ver LICENSE y MARCA.md)
# SPDX-License-Identifier: GPL-3.0-only
"""Qué acciones del agente son delicadas y piden permiso aunque esté en modo Automático (ver SECURITY.md).

No es una caja de arena: un comando puede ejecutar cualquier programa. Lo que hace es reconocer las formas corrientes de borrar,
instalar, enviar o tocar lo privado, para que la persona lo vea antes. Se mira la ruta de verdad (sin «..», enlaces ni nombres
cortos) y la orden tal como la entenderá la terminal, no solo cómo empieza."""
import ast, os, re, shutil, tempfile, urllib.parse, urllib.request
from . import osys
from .i18n import tr

# Tipos de acción delicada. Cada uno dice hasta dónde se puede recordar el permiso que da el usuario:
#   "always"  → «Siempre en esta conversación» o «Permitir siempre» (se guarda en Ajustes; se puede olvidar)
#   "session" → solo «Siempre en esta conversación» (lo que no se deshace o toca el sistema no se guarda para siempre)
#   "never"   → se pregunta cada vez (cambios graves del sistema, datos privados de Jayth, números de tarjeta)
DANGER_KINDS = {
    "borrar": (tr("Borrar archivos (van a la papelera)"), "always"),
    "instalar": (tr("Instalar o desinstalar programas"), "always"),
    "procesos": (tr("Cerrar programas o procesos"), "always"),
    "script": (tr("Scripts que usan la red, archivos o programas"), "always"),
    "abrir": (tr("Abrir programas descargados o con argumentos"), "always"),
    "red_local": (tr("Carpetas compartidas de otros equipos"), "always"),
    "borrar_cmd": (tr("Borrar con comandos (sin papelera)"), "session"),
    "git": (tr("Cambios de Git que no se deshacen"), "session"),
    "enviar": (tr("Enviar archivos a otros equipos"), "session"),
    "programar": (tr("Tareas programadas"), "session"),
    "carpeta_sistema": (tr("Escribir en carpetas del sistema"), "session"),
    "sistema": (tr("Cambios graves en el sistema"), "never"),
    "privado": (tr("Datos privados de Jayth"), "never"),
    "tarjeta": (tr("Números de tarjeta"), "never"),
    "clonar_voz": (tr("Clonar una voz a partir de un audio"), "never"),
}
_STRICT = {"never": 0, "session": 1, "always": 2}


def strictest(kinds):
    """El tipo más estricto de varios (None si no hay ninguno)."""
    order = list(DANGER_KINDS)
    ks = [k for k in kinds if k]
    return min(ks, key=lambda k: (_STRICT[DANGER_KINDS[k][1]], -order.index(k))) if ks else None


# ---------------------------------------------------------------- rutas de verdad
def _fold(p):
    return p.lower() if osys.MAC else os.path.normcase(p)        # el disco de un Mac tampoco distingue mayúsculas


def expand(s):
    """Variables de entorno como las escribe cada terminal: %X%, $env:X, ${env:X}, $X, ~."""
    s = re.sub(r"\$\{?env:(\w+)\}?", lambda m: os.environ.get(m.group(1), m.group(0)), str(s), flags=re.I)
    s = re.sub(r"^\$\{?HOME\}?(?=[\\/]|$)", lambda m: os.path.expanduser("~"), s, flags=re.I)
    return os.path.expandvars(os.path.expanduser(s))


def _plain_path(p, base=""):
    """La ruta sin disfraces (file://, \\\\?\\, \\\\localhost\\C$, flujos «:$DATA»), absoluta y sin «..»."""
    s = str(p).strip().strip("\"'")
    if s.lower().startswith("file:"):
        u = urllib.parse.urlparse(s)
        s = urllib.request.url2pathname(u.path)
        if u.netloc and u.netloc.lower() != "localhost":
            s = "\\\\" + u.netloc + s
    s = expand(s)
    if osys.WIN:
        s = s.replace("/", "\\")
        m = re.match(r"\\\\[?.]\\(UNC\\)?(.*)", s, re.I | re.S)
        if m:
            s = ("\\\\" + m.group(2)) if m.group(1) else m.group(2)
        me = re.escape(os.environ.get("COMPUTERNAME") or "localhost")
        s = re.sub(r"^\\\\(?:localhost|127\.\d+\.\d+\.\d+|::1|%s)\\([a-z])\$(?=\\|$)" % me, r"\1:", s, flags=re.I)
        if re.fullmatch(r"[A-Za-z]:", s):
            s += "\\"
        drive, rest = os.path.splitdrive(s)
        s = drive + rest.split(":")[0]                         # «settings.json::$DATA» es el mismo archivo
    if not os.path.isabs(s):
        s = os.path.join(base or os.getcwd(), s)
    return os.path.normpath(s)


def is_remote(p, base=""):
    """¿Es una carpeta compartida de otro equipo (\\\\servidor\\carpeta)? Solo con mirarla, Windows le envía las credenciales
    del usuario: por eso se pregunta antes."""
    return osys.WIN and _plain_path(p, base).startswith("\\\\")


def real_path(p, base=""):
    """La ruta a la que de verdad se llega, para comparar: sin enlaces, nombres cortos (PROGRA~1) ni mayúsculas distintas."""
    s = _plain_path(p, base)
    if not (osys.WIN and s.startswith("\\\\")):                # (una de otro equipo no se toca: ver is_remote)
        try:
            s = os.path.realpath(s)
        except (OSError, ValueError):
            pass
    return _fold(s)


def within(p, folder):
    """¿`p` es `folder` o está dentro? (las dos, ya pasadas por real_path)"""
    f = folder.rstrip("\\/")
    return p == folder or p == f or p.startswith(f + os.sep)


# ---------------------------------------------------------------- datos privados de Jayth
_REAL = {}


def _data():
    """La carpeta de datos de Jayth, por su ruta de verdad."""
    from . import paths
    if paths.DATA not in _REAL:
        _REAL[paths.DATA] = real_path(paths.DATA)
    return _REAL[paths.DATA]


def _private_real(r, folder=True):
    data = _data()
    if r == data:
        return folder                           # la carpeta entera: verla o cambiarla alcanza a los ajustes
    if not within(r, data):
        return False
    top = r[len(data) + 1:].split(os.sep)[0]
    # los ajustes (y sus copias), la bóveda y las sesiones abiertas en el navegador
    return top in ("respaldos", "credenciales", "navegador") or top.startswith("settings")


def is_private(p, base="", folder=True):
    """True si la ruta es de los datos privados de Jayth: sus ajustes, la bóveda de credenciales o las cookies del navegador.
    Las claves van cifradas, pero el agente no tiene por qué leerlos ni cambiarlos sin que el usuario lo vea."""
    return _private_real(real_path(p, base), folder)


def holds_private(p, base=""):
    """True si dentro de esa carpeta están los datos privados (mover o borrar la de arriba se los lleva)."""
    return within(_data(), real_path(p, base))


def private_filter(folder):
    """Para recorrer una carpeta sin pasar por los datos privados: función(ruta) -> True si hay que saltársela. None si la carpeta
    no tiene nada que ver con ellos, o si se pidió precisamente esa (entonces el usuario ya lo aprobó)."""
    base = real_path(folder)
    if not within(_data(), base) or _private_real(base):
        return None
    cut = len(folder.rstrip("\\/"))
    top = base.rstrip("\\/")
    return lambda fp: _private_real(top + _fold(fp[cut:]), False)


_PRIVATE_RX = re.compile(r"settings[^\\/\s\"']*\.json|(^|[\\/\"'\s])(respaldos|credenciales|navegador)([\\/\s\"']|$)", re.I)


def mentions_private(text):
    """Un comando o script que nombra los datos privados de Jayth (su carpeta y uno de esos archivos), aunque sea por partes."""
    from . import paths
    low = str(text).lower()
    low = low.replace("/", os.sep) if osys.WIN else low
    near = os.path.normpath(paths.DATA).lower() in low or "jayth_home" in low or re.search(r"jayth\W{1,6}data\b", low) or (
        "jayth" in low and re.search(r"localappdata|application support|\.local.{1,3}share|xdg_data_home|expanduser|path\.home|\$home|~", low))
    return bool(near and _PRIVATE_RX.search(str(text)))


# ---------------------------------------------------------------- carpetas del sistema y arranque
def _protected():
    if "protegidas" not in _REAL:
        temp = [real_path(tempfile.gettempdir())] + ([_fold(p) for p in ("/private/tmp", "/private/var/folders", "/var/tmp", "/tmp")] if not osys.WIN else [])
        _REAL["protegidas"] = ([real_path(p) for p in osys.protected_paths()], temp, real_path("~"))
    return _REAL["protegidas"]


def is_system(p, base=""):
    """¿Está en una carpeta del sistema? (Windows, Archivos de programa, /etc, /usr…; la temporal no cuenta)"""
    r = real_path(p, base)
    folders, temp, home = _protected()
    if within(r, home):                         # dentro de la carpeta personal solo cuentan las suyas (inicio de sesión…)
        return any(within(r, f) for f in folders if within(f, home))
    return any(within(r, f) for f in folders) and not any(within(r, t) for t in temp)


_AUTORUN = re.compile(r"[\\/](start menu[\\/]programs[\\/]startup|launchagents|launchdaemons|autostart|systemd[\\/]user|\.git[\\/]hooks)[\\/]|"
                      r"[\\/](windows)?powershell[\\/][^\\/]*profile\.ps1$|[\\/]\.ssh[\\/]|"
                      r"[\\/]\.(bash_profile|bash_login|bashrc|profile|zshrc|zprofile|zshenv|xprofile)$", re.I)


def runs_alone(p, base=""):
    """¿Lo que se escriba ahí se ejecutará solo más adelante (inicio de sesión, perfil de la terminal) o da acceso (.ssh)?"""
    return bool(_AUTORUN.search(real_path(p, base)))


# ---------------------------------------------------------------- comandos de la terminal
_UP = r"(?:sudo|doas|xargs(?:\s+-\S+(?:\s+\d+)?)*|time|nohup|exec|command|builtin|busybox|do|then|else|!|&|\.|%|start(?:\s+\"\")?|" \
      r"env(?:\s+\w+=\S+)*|\w+=\S*|wsl(?:\.exe)?(?:\s+(?:-[du]|--user|--distribution)\s+\S+|\s+--?(?:e|exec)?(?=\s))*|" \
      r"cmd(?:\.exe)?(?:\s+/\w)*\s+/[ck]|if\s+(?:not\s+)?exist\s+\S+|\S*\s-exec(?:dir)?)"


def _word(names, more=""):
    """Un programa en posición de orden (al principio, tras «;», «|», «{», «sudo», «xargs»…), con o sin su ruta. Buscarlo en
    cualquier sitio hacía saltar el permiso con textos: «git commit -m "arreglo del menú"»."""
    return re.compile(r"(?:^|[;|&({\n])\s*(?:[^;|&\n]*?\s-exec(?:dir)?\s+|(?:%s\s+)*)(?:[^\s;|&\"'(){}]*[\\/])?(?:%s)(?:\.exe)?(?=[\s;|&)}]|$)%s"
                      % (_UP, names, more), re.I)


def _any(rx):
    return re.compile(rx, re.I)


_GIT = r"\bgit(?:\.exe)?(?:\s+(?:-[Cc]\s+(?:\"[^\"]*\"|'[^']*'|\S+)|--?[\w-]+(?:=\S+)?))*\s+"
_REST = r"[^;|&\n]*"
_NET_GET = r"(?:\b(?:curl|wget|iwr|irm|Invoke-WebRequest|Invoke-RestMethod|Start-BitsTransfer|bitsadmin|certutil)\b|\.Download(?:File|String|Data)\b)"
COMMANDS = [
    ("borrar_cmd", [
        _word(r"rm|del|erase|rmdir|rd|ri|unlink|shred|sdelete(?:64)?|srm|rimraf|trash-empty"),
        _any(r"\bRemove-Item\b|\bClear-(?:Content|RecycleBin|Item)\b|\brimraf\b"),
        _any(r"\.Delete\s*\(|::Delete\s*\(|\bfs(?:\.promises)?\.(?:rm|unlink|rmdir)\b|\b(?:rm|unlink|rmdir)Sync\b"),
        _any(r"\bfind\b" + _REST + r"\s-delete\b"), _any(r"\brobocopy\b" + _REST + r"\s/(?:mir|purge)\b"),
        _any(r"\brsync\b" + _REST + r"\s--delete"), _word("truncate", r"\s+" + _REST + r"-s")]),
    ("instalar", [
        _any(r"\bpip3?(?:\.exe)?\s+uninstall\b"), _any(r"\b(?:winget|choco|scoop|port|snap|flatpak|apk)\s+(?:\w+\s+)?(?:install|uninstall|upgrade|remove|add|del)\b"),
        _any(r"\b(?:apt|apt-get|aptitude|dnf|yum|zypper)\s+(?:-\S+\s+)*(?:install|remove|purge|reinstall|upgrade|full-upgrade|dist-upgrade|autoremove|erase)\b"),
        _any(r"\b(?:pacman|yay|paru)\s+(?:-\S+\s+)*-(?-i:[SRU])"), _any(r"\bbrew\s+(?:un|re)?install\b|\bbrew\s+(?:remove|upgrade)\b"),
        _word("msiexec|dpkg|rpm|installer", r"\s+" + _REST + r"[-/](?:i|x|p|r|u|e|pkg)"),
        _any(r"\b(?:npm|pnpm|yarn)\s+" + _REST + r"(?:\s-g\b|--global\b|\bglobal\s+(?:add|remove))"),
        _any(r"\b(?:Add|Remove)-AppxP(?:ackage|rovisionedPackage)\b|\b(?:Un)?[Ii]nstall-(?:Module|Package|Script|WindowsFeature)\b|\bEnable-WindowsOptionalFeature\b")]),
    ("procesos", [
        _word("taskkill|tskill|kill|pkill|killall|spps"), _any(r"\bStop-Process\b|\.Kill\s*\("),
        _any(r"\bwmic\s+process\b" + _REST + r"\b(?:delete|terminate)\b")]),
    ("git", [
        _any(_GIT + r"clean\s+" + _REST + r"(?:-\w*f|--force)"), _any(_GIT + r"reset\s+" + _REST + r"--(?:hard|merge|keep)"),
        _any(_GIT + r"push\b" + _REST + r"(?:\s-\w*f\b|--force|--delete|--mirror|\s-d\b|\s\+\S|\s:\S)"),
        _any(_GIT + r"checkout\s+(?:" + _REST + r"\s)?(?:--(?=\s)|\.(?=\s|$)|-f\b|--force)"),
        _any(_GIT + r"restore\s+(?!" + _REST + r"--staged)"), _any(_GIT + r"branch\b" + _REST + r"(?-i:\s-D\b)"),
        _any(_GIT + r"(?:stash\s+(?:drop|clear)|reflog\s+(?:expire|delete)|filter-branch|filter-repo|gc\s+" + _REST + r"--prune)"),
        _any(r"\bgh\s+\w+\s+delete\b")]),
    ("enviar", [
        _word("scp|sftp|rcp|ncat|nc|netcat"), _any(r"\brsync\b" + _REST + r"\s\S+@?[\w.-]{2,}::?\S"),
        _any(r"\bcurl\b" + _REST + r"(?:\s(?:-T|--upload-file)\s|(?:-d|--data(?:-binary|-raw|-urlencode)?|-F|--form)\s*[\"']?[^\s\"']*@)"),
        _any(r"\b(?:iwr|irm|Invoke-WebRequest|Invoke-RestMethod)\b" + _REST + r"\s-(?:InFile|Form)\b"),
        _any(r"\b(?:Invoke-WebRequest|Invoke-RestMethod|iwr|irm)\b" + _REST + r"-Body\s+\(\s*(?:gc|cat|type|Get-Content|\[)"),
        _any(r"\.Upload(?:File|Data|String)\s*\(|\bSend-MailMessage\b")]),
    ("programar", [
        _any(r"\bschtasks(?:\.exe)?\s+" + _REST + r"/(?:create|change|delete|run)\b"), _any(r"\b(?:Register|Set|New|Unregister|Start)-ScheduledTask\b"),
        _word("crontab", r"(?!\s+-l\b)"), _word("at|batch", r"\s+(?:\d|now|noon|midnight|-f)"), _any(r"\bsystemd-run\b")]),
    ("sistema", [
        _word("format", r"(?:\.com)?\s+[a-z]:"), _any(r"\b(?:Format-Volume|Clear-Disk|Initialize-Disk|Remove-Partition|diskpart)\b"),
        _any(r"\bshutdown\b|\b(?:Stop|Restart)-Computer\b"), _word("reboot|halt|poweroff|init", r""),
        _any(r"\breg(?:\.exe)?\s+(?:delete|add|import|copy|restore|load|unload)\b|\bregedit\b" + _REST + r"\s/s\b"),
        _any(r"\b(?:New|Set|Remove|Rename|Copy|Move|Clear)-Item(?:Property)?\b" + _REST + r"(?:\bHK(?:LM|CU|CR|CC|U)\b|Registry::|HKEY_)"),
        _word("sp|ni|rp|rnp|si|cp|mv", r"\s+" + _REST + r"(?:\bHK(?:LM|CU|CR|CC|U):|Registry::)"),
        _any(r"\bnet1?(?:\.exe)?\s+(?:user|localgroup|stop|start|share|accounts)\b|\b(?:New|Set|Remove|Enable|Disable)-Local(?:User|Group\w*)\b|\bAdd-LocalGroupMember\b"),
        _any(r"\bInvoke-Expression\b|\[scriptblock\]::Create|\bExecutionContext\.InvokeCommand\b"), _word("iex"), _any(r"&\s*\(\s*[\"'$]"),
        _any(r"\b(?:powershell|pwsh)(?:\.exe)?\b" + _REST + r"\s-e(?:c|nc\w*)?\s+[\"']?[A-Za-z0-9+/=]{8}"),
        _any(r"\bbcdedit\b|\bcipher\b" + _REST + r"/w|\bvssadmin\b" + _REST + r"\b(?:delete|resize)\b|\bwbadmin\b" + _REST + r"\bdelete\b|\bshadowcopy\b" + _REST + r"\bdelete\b"),
        _any(r"\b(?:takeown|icacls|cacls)\b|\bSet-Acl\b"), _any(r"\bSet-ExecutionPolicy\b|-Verb\s+RunAs"), _word("runas|gsudo|pkexec"),
        _any(r"\b(?:Set|Add|Remove)-MpPreference\b|\bDisable-\w+|\bnetsh\b" + _REST + r"\b(?:advfirewall|firewall|portproxy|set|add|delete)\b|\b(?:New|Set|Remove)-NetFirewall\w+"),
        _any(r"\bsc(?:\.exe)?\s+(?:\\\\\S+\s+)?(?:delete|config|create|stop|start|failure)\b|\b(?:New|Set|Remove|Stop|Restart|Suspend)-Service\b"),
        _any(r"\bmove-item\b" + _REST + r"\\windows"),
        _word("sudo|doas"), _word("su", r"(?:\s+-|\s+\w|\s*$)"), _any(r"\bmkfs(?:\.\w+)?\b|\bdd\s+" + _REST + r"\bof="),
        _any(r"\bsystemctl\s+(?:--\S+\s+)*(?:stop|disable|enable|mask|restart|poweroff|reboot|link)\b|\blaunchctl\s+(?:unload|remove|bootout|load|bootstrap|enable|disable)\b"),
        _any(r"\bchmod\s+(?:-\S+\s+)*(?:-\w*R|--recursive|\+s|[24]\d{3})|\bchmod\s+\S+\s+/(?:\s|$)"), _any(r"\bchown\b|\bchattr\b|\bvisudo\b|\busermod\b|\bpasswd\b"),
        _any(r"\bdefaults\s+(?:write|delete)\b|\bcsrutil\b|\bspctl\b|\btccutil\b|\bdiskutil\s+(?:erase|partition|unmount|reformat|apfs)"),
        _any(r"\bosascript\b.*administrator privileges"), _any(r">\s*/dev/(?:sd|nvme|disk|hd|vd)"), _any(r":\(\)\s*\{.*\};\s*:"),
        # descargar algo y ejecutarlo sin verlo
        _any(_NET_GET + r"[^\n]*\|\s*(?:sudo\s+)?(?:iex|Invoke-Expression|(?:ba|z|da|k|fi)?sh|python[\d.]*|node|perl|ruby|php|powershell|pwsh|cmd)\b"),
        _any(r"(?:<\(|\$\(|`)\s*(?:curl|wget)\b"), _any(r"\biex\b[^\n]*" + _NET_GET)]),
]
# quien ejecuta lo que va entre comillas o le llega por la tubería: entonces ese texto también es una orden
_RUNS_TEXT = re.compile(r"\b(?:cmd(?:\.exe)?\s+(?:/\w\s+)*/[ck]|(?:ba|z|da|k|fi)?sh\s+(?:-\w+\s+)*-\w*c|(?:powershell|pwsh)(?:\.exe)?\b|wsl\b|ssh\b|iex\b|Invoke-Expression|"
                        r"Invoke-Command|eval\b|xargs\b|forfiles\b|Start-Process|start\b|osascript|node\s+(?:-e|--eval|-p)|perl\s+-\w*e|ruby\s+-e|"
                        r"scriptblock|su\s+-c|watch\b|env\b)|\|\s*(?:sudo\s+)?(?:ba|z|da)?sh\b|\|\s*(?:cmd|powershell|pwsh)\b", re.I)
_PY_RUN = re.compile(r"\b(?:python[\d.]*|py|pypy3?)(?:\.exe)?\b", re.I)


def _unveil(cmd):
    """La orden como la entenderá la terminal: sin las marcas que solo sirven para partir palabras (Re`move-Item, d^el)."""
    if osys.WIN:
        cmd = re.sub(r"`(?=[A-Za-z])", "", re.sub(r"`\r?\n", " ", cmd))
        if re.search(r"\bcmd(\.exe)?\b", cmd, re.I):
            cmd = re.sub(r"\^(?=[A-Za-z])", "", cmd)
    else:
        cmd = re.sub(r"\\\n", " ", cmd)
        cmd = re.sub(r"(?<=[\s;|&(])\\(?=[a-z])", "", " " + cmd)[1:]       # \rm (saltarse un alias)
        cmd = re.sub(r"(?<=[a-z])(''|\"\")(?=[a-z])", "", cmd)
    return cmd


_HEREDOC = re.compile(r"<<-?\s*(['\"]?)(\w+)\1([^\n]*)\n(.*?)(?:\n[ \t]*\2(?=\s|$)|\Z)", re.S)
_HERESTR = re.compile(r"@(['\"])[ \t]*\r?\n(.*?)\r?\n\1@", re.S)


def _split_code(cmd):
    """(orden sin textos que solo son datos, [código de Python que va dentro]). Los textos entre comillas se quitan, salvo que
    haya quien los ejecute (cmd /c "…", bash -c "…", … | sh): entonces cuentan como una orden más."""
    codes, runs = [], bool(_RUNS_TEXT.search(cmd))
    python = _PY_RUN.search(cmd)

    def block(m):
        body = m.group(4) if m.re is _HEREDOC else m.group(2)
        if python:
            codes.append(body)
        return (m.group(3) + "\n" if m.re is _HEREDOC else " ") + ("\n" + body + "\n" if runs else " _ ")
    cmd = _HERESTR.sub(block, _HEREDOC.sub(block, cmd))
    for m in re.finditer(r"\s-c\s+(\"(?:[^\"\\]|\\.|`.)*\"|'[^']*')", cmd):
        if python and _PY_RUN.search(cmd[:m.start()]):
            codes.append(m.group(1)[1:-1].replace('\\"', '"').replace('`"', '"'))
            cmd = cmd.replace(m.group(1), " _ ", 1)

    def quoted(m):
        s = m.group(0)
        if runs:
            return " ;" + s[1:-1] + "; "
        return s if not re.search(r"\s", s) else s[0] + "_" + s[0]          # un texto con espacios es un dato, no una orden
    return re.sub(r"\"(?:[^\"\\\n]|\\.)*\"|'[^'\n]*'", quoted, cmd), codes


_TOKEN = re.compile(r"\"([^\"]*)\"|'([^']*)'|((?:\\.|[^\s\"';|&(){}<>,=])+)" if not osys.WIN else r"\"([^\"]*)\"|'([^']*)'|([^\s\"';|&(){}<>,=]+)")
_WRITES = re.compile(r"\b(?:cp|copy|copy-item|mv|move|move-item|xcopy|robocopy|set-content|add-content|out-file|new-item|tee|tee-object|mkdir|md|ln|"
                     r"install|mklink|expand-archive|rename-item|ren)\b", re.I)


def _tokens(seg):
    out = []
    for m in _TOKEN.finditer(seg):
        t = next(g for g in m.groups() if g is not None)
        if m.group(3) and not osys.WIN:
            t = re.sub(r"\\(.)", r"\1", t)
        if t and len(t) < 500:
            out.append((m.start(), t))
    return out[:200]


def _command_paths(cmd, cwd):
    """Tipos delicados por las rutas que toca una orden: datos privados, otros equipos y carpetas del sistema. Sigue los «cd» de la
    propia orden."""
    kinds, here = set(), real_path(cwd)
    data = _data()
    from . import paths
    home = real_path(paths.HOME)
    deep = bool(re.search(r"\s-recurse\b|\s-r\b|\s-\w*r\w*\s|\s--recursive|\s/s\b|\brg\b|\bfd\b|\bfind\b|\brobocopy\b|\brsync\b|\btar\b|\bzip\b|"
                          r"compress-archive|\bxcopy\b", cmd, re.I))
    if _private_real(here):
        kinds.add("privado")
    for seg in re.split(r"[;|&\n]+", cmd):
        toks = _tokens(seg)
        words = [t for _p, t in toks]
        if not words:
            continue
        if words[0].lower() in ("cd", "sl", "chdir", "pushd", "set-location", "push-location"):
            dest = [w for w in words[1:] if not re.match(r"[-/][A-Za-z]+$", w)]
            if dest:
                if is_remote(dest[-1], here):
                    kinds.add("red_local")
                here = real_path(dest[-1], here)
                if _private_real(here):
                    kinds.add("privado")
            continue
        found = []
        for pos, t in toks:
            if t.startswith("-") or "://" in t and not t.lower().startswith("file:"):
                continue
            if osys.WIN and re.match(r"\\\\[\w.-]+\\[\w$.-]+", t):
                if is_remote(t, here):
                    kinds.add("red_local")
                    continue
            if not re.search(r"[\\/.~%$*]", t):
                continue
            wild = re.search(r"[*?\[]", t)
            whole = t
            if wild:                                      # «data\*.json»: cuenta la carpeta de donde cuelga
                t = re.split(r"[\\/]", t[:wild.start()])
                t = os.sep.join(t[:-1]) or ("." if not whole.startswith(("/", "\\")) else os.sep)
            try:
                r = real_path(t, here)
            except (OSError, ValueError):
                continue
            if _private_real(r) or (wild and r == home) or (deep and within(data, r)):
                kinds.add("privado")
            found.append((pos, whole, r))
        if deep and within(data, here):
            kinds.add("privado")
        redirect = [m.end() for m in re.finditer(r">+\s*|-(?:Destination|OutFile|FilePath|o)\s+", seg, re.I)]
        dest = [f for f in found if any(f[0] - 1 <= e <= f[0] + 1 for e in redirect)] + (found[-1:] if _WRITES.search(seg) else [])
        for _pos, _t, r in dest:
            if is_system(r) and r not in ("/dev/null", "/dev/stdout", "/dev/stderr", "/dev/tty"):
                kinds.add("carpeta_sistema")
            if runs_alone(r):
                kinds.add("programar")
    return kinds


def _runs_download(cmd):
    """Descarga un archivo y lo ejecuta en la misma orden («iwr … -OutFile a.exe; .\\a.exe», «curl -o a.sh … && bash a.sh»)."""
    if not re.search(_NET_GET, cmd, re.I):
        return False
    names = [m.group(1) for m in re.finditer(r"(?:-OutFile|-Destination|-o|--output|-O)\s+[\"']?([^\s\"';|&]+)", cmd)]
    names += [m.group(1) for m in re.finditer(r"DownloadFile\s*\([^)]*,\s*[\"']([^\"']+)", cmd, re.I)]
    if re.search(r"\bwget\b|\bcurl\b[^;|&\n]*\s-(?:\w*O|-remote-name)", cmd):
        names += [m.group(1).split("?")[0].rsplit("/", 1)[-1] for m in re.finditer(r"https?://([^\s\"';|&]+)", cmd)]
    for n in {re.split(r"[\\/]", x)[-1] for x in names if x}:
        if len(n) < 2:
            continue
        run = r"(?:^|[;|&\n(])\s*(?:&\s*|sudo\s+|start(?:-process)?\s+(?:-filepath\s+)?|\.\s+|(?:ba|z)?sh\s+(?:-\w+\s+)*|python[\d.]*\s+|py\s+|node\s+|msiexec\b[^;|&\n]*|" \
              r"cmd\s+/c\s+|(?:powershell|pwsh)\b[^;|&\n]*?|installer\b[^;|&\n]*)?[\"']?(?:[^\s;|&\"']*[\\/])?%s(?=[\"'\s;|&)]|$)" % re.escape(n)
        if re.search(run, cmd, re.I):
            return True
    return False


def command_kind(cmd, cwd=""):
    """Tipo de un comando delicado (None si no lo es). Si mezcla varios, manda el más estricto."""
    raw = str(cmd or "")
    if mentions_private(raw):
        return "privado"
    raw = _unveil(raw)
    text, codes = _split_code(raw)
    kinds = {k for k, rxs in COMMANDS if any(r.search(text) for r in rxs)}
    if _runs_download(raw):
        kinds.add("sistema")
    for code in codes:
        k = python_kind(code, cwd)
        if k:
            kinds.add("borrar_cmd" if k == "script" and _PY_DELETE.search(code) else k)
    kinds |= _command_paths(raw.replace("\\;", " "), cwd or os.getcwd())     # («-exec … \\;» no es la raíz del disco)
    return strictest(kinds)


# ---------------------------------------------------------------- scripts de Python
_PY_NET = {"socket", "ssl", "requests", "httpx", "aiohttp", "http", "ftplib", "smtplib", "poplib", "imaplib", "telnetlib", "nntplib", "xmlrpc", "websocket",
           "websockets", "paramiko", "urllib3", "webbrowser", "selenium", "playwright", "boto3", "socketserver"}
_PY_PROC = {"subprocess", "ctypes", "winreg", "_winreg", "pty", "pexpect", "win32api", "win32com", "pywintypes", "pyautogui", "pynput", "pywinauto", "_winapi",
            "send2trash", "runpy", "importlib", "msvcrt"}
_OS_CALLS = {"remove", "unlink", "rmdir", "removedirs", "system", "popen", "startfile", "kill", "killpg", "truncate", "replace", "rename", "renames",
             "execv", "execve", "execvp", "execl", "execlp", "spawnl", "spawnv", "spawnve", "posix_spawn", "fork", "symlink", "link", "chmod", "chown"}
_PY_DELETE = re.compile(r"\b(rmtree|unlink|rmdir|removedirs|truncate)\b|\bos\.remove\b|\bimport\s+[^\n]*\bremove\b")
_PY_OLD = re.compile(r"\b(os\.(remove|unlink|rmdir|system|popen|startfile)|shutil\.(rmtree|move)|subprocess|socket|urllib|requests|ctypes|winreg|eval\(|exec\(|"
                     r"__import__)")


def python_kind(code, base=""):
    """Tipo de un script de análisis: no debería borrar, lanzar programas, usar la red ni mirar lo privado (None si no lo hace).
    Se mira el código ya analizado: «from os import remove» o «Path(x).unlink()» no se escapan, y un comentario no salta."""
    code = str(code or "")
    if mentions_private(code):
        return "privado"
    try:
        tree = ast.parse(code)
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return "script" if _PY_OLD.search(code) else None
    kinds, urllib_ok = set(), True
    walks = bool(re.search(r"\b(walk|rglob|glob|iterdir|scandir|listdir)\b", code))
    for n in ast.walk(tree):
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            mods = [a.name for a in n.names] if isinstance(n, ast.Import) else [n.module or ""]
            for m in mods:
                top = m.split(".")[0]
                if top in _PY_NET or top in _PY_PROC:
                    kinds.add("script")
                if top == "urllib" and m != "urllib.parse":
                    urllib_ok = False
                if isinstance(n, ast.ImportFrom):
                    names = {a.name for a in n.names}
                    if (m == "os" and names & _OS_CALLS) or (m == "shutil" and names & {"rmtree", "move"}) or (m == "urllib" and names - {"parse"}):
                        kinds.add("script")
                    if m == "urllib" and names <= {"parse"}:
                        urllib_ok = True
        elif isinstance(n, ast.Attribute):
            owner = n.value.id if isinstance(n.value, ast.Name) else ""
            if owner == "os" and n.attr in _OS_CALLS or owner == "shutil" and n.attr in ("rmtree", "move"):
                kinds.add("script")
            if n.attr in ("unlink", "rmtree", "rmdir", "removedirs", "import_module", "urlretrieve"):
                kinds.add("script")
        elif isinstance(n, ast.Name) and n.id in ("__import__", "__builtins__"):
            kinds.add("script")
        elif isinstance(n, ast.Call):
            f = n.func
            name = f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else ""
            if isinstance(f, ast.Name) and name in ("eval", "exec", "compile"):
                kinds.add("script")
            if isinstance(f, ast.Name) and name == "getattr" and n.args and isinstance(n.args[0], ast.Name) and n.args[0].id in ("os", "shutil", "builtins"):
                kinds.add("script")
            if name.startswith("read_") or name in ("urlopen", "imread", "to_csv", "to_json", "to_parquet", "load_dataset"):    # pandas también lee y escribe en la red
                if any(isinstance(c, ast.Constant) and isinstance(c.value, str) and re.match(r"(?:https?|ftp|s3|gs|az)://", c.value)
                       for a in n.args for c in ast.walk(a)):
                    kinds.add("script")
        elif isinstance(n, ast.Constant) and isinstance(n.value, str) and 2 < len(n.value) < 400 and re.search(r"[\\/~%]", n.value) \
                and "\n" not in n.value and "://" not in n.value.replace("file://", ""):
            try:
                if is_remote(n.value, base) and re.match(r"(?:\\\\|//)[\w.-]+[\\/]\w", n.value):
                    kinds.add("red_local")
                    continue
                r = real_path(n.value, base)
            except (OSError, ValueError):
                continue
            if _private_real(r) or (walks and within(_data(), r)):
                kinds.add("privado")
    if not urllib_ok:
        kinds.add("script")
    return strictest(kinds)


# ---------------------------------------------------------------- abrir programas
_RUNNABLE = {".exe", ".com", ".bat", ".cmd", ".ps1", ".psm1", ".msi", ".msp", ".msix", ".msixbundle", ".appx", ".appxbundle", ".appinstaller", ".vbs", ".vbe",
             ".js", ".jse", ".wsf", ".wsh", ".scr", ".pif", ".hta", ".cpl", ".reg", ".lnk", ".url", ".jar", ".msc", ".inf", ".application", ".gadget", ".chm",
             ".py", ".pyw", ".sh", ".command", ".tool", ".app", ".pkg", ".mpkg", ".dmg", ".scpt", ".workflow", ".desktop", ".appimage", ".run", ".deb", ".rpm",
             ".iso", ".img", ".vhd", ".vhdx", ".settingcontent-ms", ".rdp", ".diagcab", ".library-ms", ".search-ms"}
_SAFE_LINKS = {"http", "https", "mailto", "ms-settings", "tel"}


def opens_program(target, base=""):
    """¿Abrir eso ejecutaría algo que no está instalado (un programa o script recién descargado, un acceso directo…)? Los programas
    instalados y los documentos se abren sin preguntar."""
    t = str(target).strip().strip("\"'")
    m = re.match(r"([a-z][a-z0-9+.-]+):", t, re.I)
    if m and m.group(1).lower() != "file":                          # enlaces de otros programas (search-ms:, vscode:…)
        return m.group(1).lower() not in _SAFE_LINKS
    p = _plain_path(t, base)
    if not os.path.exists(p):
        found = shutil.which(t)                                     # «notepad», «code»: lo que ya se puede ejecutar por su nombre
        if not found:
            return bool(re.search(r"[\\/]", t)) and os.path.splitext(t)[1].lower() in _RUNNABLE
        p = found
    ext = os.path.splitext(p)[1].lower()
    if os.path.isdir(p) and ext != ".app":
        return False
    if ext not in _RUNNABLE and (osys.WIN or not os.access(p, os.X_OK) or os.path.isdir(p)):
        return False
    return not _installed(p)


def _installed(p):
    r, home = real_path(p), real_path("~")
    where = [real_path(x) for x in osys.protected_paths()]
    if osys.WIN:
        local = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Local")
        where += [real_path(os.path.join(local, "Programs")), real_path(os.path.join(local, "Microsoft", "WindowsApps")),
                  real_path(os.path.join(os.environ.get("APPDATA") or "", "Microsoft", "Windows", "Start Menu"))]
    else:
        where += [_fold(x) for x in ("/usr", "/bin", "/opt", "/snap", "/nix", "/var/lib/flatpak")] + [real_path("~/applications"), real_path("~/.local/bin"),
                                                                                                    real_path("~/.local/share/applications")]
    temp = real_path(tempfile.gettempdir())
    return any(within(r, w) for w in where if w != home) and not within(r, temp)


# ---------------------------------------------------------------- lo que pregunta el agente
_PATH_ARGS = ("path", "paths", "source", "dest", "folder", "save_to", "cwd", "target", "file", "files", "audio", "image", "images", "reference", "music", "output",
              "options_from")
_OUT_ARGS = ("path", "dest", "save_to", "output")
_WRITERS = {"write_file", "edit_file", "multi_edit", "replace_in_files", "create_document", "review_files", "query_tables", "move_path", "download_file", "screenshot", "browser_screenshot",
            "generate_image", "generate_speech", "generate_music", "create_video", "edit_video", "transcribe_audio"}


def _args_paths(args, keys):
    """Todas las rutas de unos argumentos, también las que van en listas o dentro de escenas."""
    out = []
    for k, v in (args or {}).items():
        for x in v if isinstance(v, list) else [v]:
            if isinstance(x, dict):
                out += _args_paths(x, keys)
            elif isinstance(x, str) and x.strip() and k in keys and "\n" not in x:
                if not re.match(r"[a-z][a-z0-9+.-]+:(?!\\)", x, re.I) or x.lower().startswith("file:"):
                    out.append(x)
    return out


def danger_kind(name, args, ctx):
    """Tipo de acción delicada (clave de DANGER_KINDS) o None si no lo es. Las delicadas se confirman también en el modo
    automático, salvo que el usuario haya dicho que se permitan siempre (en la conversación o en Ajustes)."""
    try:
        args = args if isinstance(args, dict) else {}
        base = str(getattr(ctx, "workspace", "") or os.getcwd())
        ps = _args_paths(args, _PATH_ARGS)
        if str(args.get("url") or "").lower().startswith(("file:", "\\\\")):
            ps.append(str(args["url"]))
        if any(is_private(p, base) for p in ps):
            return "privado"
        kinds = set()
        if name in ("delete_path", "move_path") and any(holds_private(p, base) for p in ps):
            return "privado"                    # la carpeta de arriba se lleva los ajustes y las claves
        ws = _plain_path(base)
        if any(is_remote(p, base) and not within(_fold(_plain_path(p, base)), _fold(ws)) for p in ps):
            kinds.add("red_local")
        if name == "run_command":
            kinds.add(command_kind(args.get("command"), _plain_path(args["cwd"], base) if args.get("cwd") else base))
        elif name == "run_python":              # un script de análisis no debería borrar, lanzar programas ni usar la red
            kinds.add(python_kind(args.get("code"), base))
        elif name == "browser_type":            # algo que parece un número de tarjeta: siempre lo confirma el usuario
            kinds.add("tarjeta" if re.search(r"(?<!\d)(?:\d[ -]?){13,19}(?!\d)", str(args.get("text", ""))) else None)
        elif name == "schedule_task":
            kinds.add("programar")              # una tarea que se ejecutará sola
        elif name == "create_voice":
            kinds.add("clonar_voz" if args.get("audio") else None)      # imitar la voz de una persona: lo confirma cada vez
        elif name == "delete_path":
            kinds.add("borrar")
        elif name == "open_target":
            kinds.add("abrir" if args.get("args") or opens_program(args.get("target") or "", base) else None)
        if name in _WRITERS:
            for p in _args_paths(args, _OUT_ARGS + (("source",) if name == "move_path" else ())):
                if not is_remote(p, base):
                    kinds.add("carpeta_sistema" if is_system(p, base) else "programar" if runs_alone(p, base) else None)
        return strictest(kinds)
    except Exception:
        return "sistema"


def is_dangerous(name, args, ctx):
    """Acciones que piden confirmación incluso en modo automático (salvo que el usuario las haya permitido siempre)."""
    return danger_kind(name, args, ctx) is not None
