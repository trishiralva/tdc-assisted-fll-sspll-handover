"""Run Spectre (GPDK090) on the Cadence VM over SSH and parse the results on Windows."""
import os, re, subprocess, numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VM = 'buet@cadvm'
OPT = ['-o', 'BatchMode=yes', '-o', 'ConnectTimeout=8', '-o', 'LogLevel=ERROR',
       '-o', 'ServerAliveInterval=10', '-o', 'ServerAliveCountMax=6']
REMOTE = 'dvd_pbl_g90'
SPECTRE = 'spectre'      # loop.py points this at the Verilog-A capable shadow tree (vm_va_fix.sh)
MODELS = '/home/buet/cadence/gpdk090_v4.6/models/spectre/gpdk090.scs'
VDD = 1.2
CORNERS = {'TT': ('NN', 27, 1.0), 'SS': ('SS', 125, 0.9), 'FF': ('FF', -40, 1.1)}


def header(corner):
    sec, temp, k = CORNERS[corner]
    return ('simulator lang=spectre\nglobal 0\ninclude "%s" section=%s\n'
            'parameters vsup=%g\nsimopt options temp=%g save=selected\n' % (MODELS, sec, VDD * k, temp))


def n(name, d, g, s, b, w, l=0.1, m=1):
    return '%s (%s %s %s %s) gpdk090_nmos1v w=%gu l=%gu m=%g\n' % (name, d, g, s, b, w, l, m)


def p(name, d, g, s, b, w, l=0.1, m=1):
    return '%s (%s %s %s %s) gpdk090_pmos1v w=%gu l=%gu m=%g\n' % (name, d, g, s, b, w, l, m)


def ssh(cmd):
    return subprocess.run(['ssh'] + OPT + [VM, cmd], capture_output=True, text=True)


def run(name, netlist, keep_netlist=True):
    """Simulate one netlist; return list of plots [{signal: array}]. The raw file on the VM is removed."""
    for sub in ('netlists', 'logs', 'raw_tmp'):
        os.makedirs(os.path.join(ROOT, sub), exist_ok=True)
    local = os.path.join(ROOT, 'netlists', name + '.scs')
    with open(local, 'w', newline='\n') as f:
        f.write(netlist)
    d = '%s/%s' % (REMOTE, name)
    ssh('mkdir -p ' + d)
    subprocess.run(['scp', '-O', '-q'] + OPT + [local, '%s:%s/tb.scs' % (VM, d)], check=True)
    ssh('source ~/.bashrc >/dev/null 2>&1; cd %s && %s tb.scs -format nutascii -raw tb.raw '
        '=log spectre.log >/dev/null 2>&1; gzip -f tb.raw' % (d, SPECTRE))
    log = os.path.join(ROOT, 'logs', name + '.log')
    subprocess.run(['scp', '-O', '-q'] + OPT + ['%s:%s/spectre.log' % (VM, d), log], check=True)
    tail = open(log, errors='replace').read()
    raw = os.path.join(ROOT, 'raw_tmp', name + '.raw.gz')
    got = subprocess.run(['scp', '-O', '-q'] + OPT + ['%s:%s/tb.raw.gz' % (VM, d), raw])
    ssh('rm -rf ' + d)
    if not re.search(r'completes with 0 errors', tail) or got.returncode:
        raise RuntimeError('spectre failed for %s:\n%s' % (name, tail[-3000:]))
    plots = parse(raw)
    os.remove(raw)
    return plots


def parse(path):
    import gzip
    lines = gzip.open(path, 'rt', errors='replace').read().split('\n')
    plots, i = [], 0
    while i < len(lines):
        if lines[i].startswith('No. Variables:'):
            nv = int(lines[i].split(':')[1])
        elif lines[i].startswith('No. Points:'):
            npt = int(lines[i].split(':')[1])
        elif lines[i].startswith('Variables:'):
            first = lines[i][len('Variables:'):].split()
            names = [first[1]] if first else []
            i += 1
            while len(names) < nv:
                names.append(lines[i].split()[1])
                i += 1
            assert lines[i].startswith('Values:'), lines[i]
            toks = []
            rest = lines[i][len('Values:'):].split()
            toks += rest
            i += 1
            while len(toks) < npt * (nv + 1):
                toks += lines[i].split()
                i += 1
            if any(',' in z for z in toks[:2 * (nv + 1)]):
                toks = [z.split(',')[0] for z in toks]
            a = np.array(toks, dtype=float).reshape(npt, nv + 1)[:, 1:]
            plots.append({nm: a[:, k] for k, nm in enumerate(names)})
            continue
        i += 1
    return plots


def crossings(t, v, level, tstart=0.0):
    idx = np.where((v[:-1] < level) & (v[1:] >= level) & (t[1:] > tstart))[0]
    return t[idx] + (level - v[idx]) * (t[idx + 1] - t[idx]) / (v[idx + 1] - v[idx])


def freq(plot, sig, tstart, min_swing=0.2):
    t, v = plot['time'], plot[sig]
    w = v[t > tstart]
    if w.max() - w.min() < min_swing:
        return 0.0
    c = crossings(t, v, (w.max() + w.min()) / 2, tstart)
    return (len(c) - 1) / (c[-1] - c[0]) if len(c) > 2 else 0.0


def avg(plot, sig, tstart):
    t, v = plot['time'], plot[sig]
    k = t > tstart
    return np.trapezoid(v[k], t[k]) / (t[k][-1] - t[k][0])
