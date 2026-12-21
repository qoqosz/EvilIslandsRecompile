#!/usr/bin/env python3
"""Writes the float arithmetic of a straight-line x87 stretch of the game as C++.

  tools/fp_expr.py <disasm.txt> <first>-<last> reg=name ...  [--out reg=name]

<disasm.txt> is objdump -d of game.exe (tools/relift.sh's input; see docs).
The stretch may hold only x87 loads/arithmetic/stores through [reg+disp] (or an
absolute address), loads and stores through esp/ebp (the function's own stack:
kept as floats in locals, as the guest rounds them), and nothing else. Each
`reg=name` names the C++ guest address variable the register held at <first>.
Prints, in the guest's order of operations (binary64 arithmetic, a float store
rounds): the loads of every distinct float the stretch reads (each checked
finite: `bad |= ...`), then each store to guest memory as St<float>(...).
The caller proves the stores do not alias the loads and checks `bad` and the
stored values (tl.h Fits) before storing; see src/fp/*.cpp for the pattern.
"""
import bisect
import re
import sys


def parse(path):
    A, T = [], []
    for l in open(path):
        m = re.match(r'^ *([0-9a-f]{6}):\s*(.*)', l)
        if m:
            A.append(int(m[1], 16))
            T.append(re.sub(r'\s+', ' ', m[2]).replace('dword ptr ', '').replace('qword ptr ', 'q:').split(' <')[0])
    return A, T


def main():
    path, rng, *rest = sys.argv[1:]
    regs = dict(x.split('=') for x in rest if '=' in x and not x.startswith('--'))
    skip = {int(v, 16) for x in rest if x.startswith('--skip=') for v in x[7:].split(',')}
    A, T = parse(path)
    a, b = (int(x, 16) for x in rng.split('-'))
    st = []
    leaves = {}      # key -> C++ variable
    locals_ = {}     # stack slot -> C++ variable holding the stored float
    stores = []      # (addr C++ expression, expression)
    lines = []

    def addr(m):
        mm = re.match(r'\[(\w+)(?: \+ (0x[0-9a-f]+))?\]$', m) or re.match(r'\[(0x[0-9a-f]+)\]$', m)
        if not mm:
            sys.exit(f'unsupported operand {m}')
        return mm

    def leaf(m):
        mm = addr(m)
        base = mm[1]
        disp = int(mm[2], 16) if len(mm.groups()) > 1 and mm[2] else 0
        if base.startswith('0x'):
            key = ('abs', int(base, 16))
            return key, f'0x{int(base, 16):X}u'
        if base in ('esp', 'ebp'):
            return ('stack', base, disp), None
        if base not in regs:
            sys.exit(f'register {base} unbound (give {base}=name)')
        return (regs[base], disp), f'{regs[base]} + 0x{disp:X}u'

    def load(m):
        key, ad = leaf(m)
        if key[0] == 'stack':
            if key not in locals_:
                sys.exit(f'read of stack slot {key} before a store')
            return locals_[key]
        if key not in leaves:
            name = f'in{len(leaves)}'
            leaves[key] = (name, ad)
        return leaves[key][0]

    def store(m, e):
        key, ad = leaf(m)
        if key[0] == 'stack':
            name = f'loc{len(locals_)}'
            locals_[key] = name
            lines.append(f'const double x{name} = {e};')
            lines.append(f'bad = bad || !Fits(x{name});')
            lines.append(f'const double {name} = double(float(x{name}));')
        else:
            stores.append((ad, e))

    for i in range(bisect.bisect_left(A, a), bisect.bisect_right(A, b)):
        if A[i] in skip:
            continue
        t = T[i]
        op, _, rest_ = t.partition(' ')
        args = [x.strip() for x in rest_.split(',')] if rest_ else []
        sym = {'fadd': '+', 'fmul': '*', 'fsub': '-', 'fdiv': '/'}
        if op == 'fld':
            if args[0].startswith('st'):
                d = int(re.search(r'\d', args[0])[0])
                st.append(st[-1 - d])
            else:
                st.append(load(args[0]))
        elif op in ('fadd', 'fmul', 'fsub', 'fsubr', 'fdiv', 'fdivr'):
            base = op.rstrip('r') if op in ('fsubr', 'fdivr') else op
            rev = op in ('fsubr', 'fdivr')
            if len(args) == 1:
                x, y = st[-1], load(args[0])
                st[-1] = f'({y} {sym[base]} {x})' if rev else f'({x} {sym[base]} {y})'
            else:
                d = 0 if args[0] == 'st' else int(re.search(r'\d', args[0])[0])
                s = 0 if args[1] == 'st' else int(re.search(r'\d', args[1])[0])
                x, y = st[-1 - d], st[-1 - s]
                st[-1 - d] = f'({y} {sym[base]} {x})' if rev else f'({x} {sym[base]} {y})'
        elif op in ('faddp', 'fmulp', 'fsubp', 'fsubrp', 'fdivp', 'fdivrp'):
            base = {'faddp': 'fadd', 'fmulp': 'fmul', 'fsubp': 'fsub', 'fsubrp': 'fsub', 'fdivp': 'fdiv', 'fdivrp': 'fdiv'}[op]
            rev = op in ('fsubrp', 'fdivrp')
            d = int(re.search(r'\d', args[0])[0])
            x, y = st[-1 - d], st[-1]
            st[-1 - d] = f'({y} {sym[base]} {x})' if rev else f'({x} {sym[base]} {y})'
            st.pop()
        elif op == 'fxch':
            d = int(re.search(r'\d', args[0])[0]) if args else 1
            st[-1], st[-1 - d] = st[-1 - d], st[-1]
        elif op in ('fstp', 'fst'):
            if args[0].startswith('st'):
                if re.sub(r'\D', '', args[0]) not in ('', '0') or op != 'fstp':
                    sys.exit('only fstp st(0) is supported')
                st.pop()
                continue
            store(args[0], st[-1])
            if op == 'fstp':
                st.pop()
        elif op in ('fchs', 'fabs'):
            st[-1] = f'(-{st[-1]})' if op == 'fchs' else f'std::fabs({st[-1]})'
        else:
            sys.exit(f'{A[i]:x}: unsupported instruction {t}')
    if st:
        sys.exit(f'x87 stack not empty at the end: {st}')
    print('  // Generated by tools/fp_expr.py; the guest\'s order of operations.')
    print('  bool bad = false;')
    for key, (name, ad) in leaves.items():
        print(f'  const double {name} = LdFinite(g_guest_base + {ad}, &bad);')
    for l in lines:
        print('  ' + l)
    # Each stored value: the binary64 result d<k> (checked with Fits by the
    # caller) and the float o<k> that is stored.
    for k, (ad, e) in enumerate(stores):
        print(f'  const double d{k} = {e};')
        print(f'  const float o{k} = float(d{k});')
    n = len(stores)
    print(f'  bad = bad || !(' + ' && '.join(f'Fits(d{k})' for k in range(n)) + ');')
    print('  //WRITES')
    for k, (ad, e) in enumerate(stores):
        print(f'  St<float>({ad}, o{k});')


if __name__ == '__main__':
    main()
