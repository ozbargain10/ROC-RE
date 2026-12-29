#!/usr/bin/env python3
"""x87 mini-emulator for FUN_10017140 (stat -> 256/ch noise table).

Reads the objdump text of the function, executes it with a small x87 stack
(Python floats = 80-bit semantics approximated by double) and a flat memory
model, feeds the 256x256 stat at 0x100c02c0 and reads the 3x256 float table
written at 0x10327860.  Used to authorise the hand transcription in
17_f17140_model.py, then kept as the reference implementation.
"""
import re
import struct
import sys
import numpy as np

OBJ = re.compile(r'^\s*([0-9a-f]+):\s+((?:[0-9a-f]{2} )+)\s*(\S+)\s*(.*?)\s*$')

REGMAP = {'%eax': 'eax', '%ebx': 'ebx', '%ecx': 'ecx', '%edx': 'edx',
          '%esi': 'esi', '%edi': 'edi', '%ebp': 'ebp', '%esp': 'esp'}


def parse(path, lo, hi):
    ins = {}
    order = []
    for line in open(path):
        m = OBJ.match(line)
        if not m:
            continue
        a = int(m.group(1), 16)
        if a < lo or a >= hi:
            continue
        ins[a] = (m.group(3), m.group(4))
        order.append(a)
    return ins, order


class Machine:
    def __init__(self, code, stat, base=0x10000000):
        self.code = code
        self.mem = {}      # byte-addressed sparse store of ints (32-bit words kept as bytes)
        self.reg = {k: 0 for k in ('eax', 'ebx', 'ecx', 'edx', 'esi', 'edi', 'ebp', 'esp')}
        self.st = []       # x87 stack, index 0 = top
        self.CF = self.ZF = self.SF = self.OF = self.PF = 0
        # memory: use a bytearray for the 3*65536 stat and the table, plus a stack area
        self.base = base
        self.stat = stat.astype(np.float32)
        self.table = np.zeros((3, 256), dtype=np.float32)
        self.stack_area = bytearray(0x40000)
        self.stack_base = 0x0C000000
        self.esp = self.stack_base + 0x30000
        self.label = np.zeros((3, 256 * 256), dtype=np.uint8)
        self.tablevals = {}
        self.instrs = 0

    # --- memory helpers (32-bit little endian) ---
    def rd32(self, a):
        if self.stack_base <= a < self.stack_base + len(self.stack_area):
            o = a - self.stack_base
            return struct.unpack_from('<I', self.stack_area, o)[0]
        if 0x100c02c0 <= a < 0x100c02c0 + 3 * 65536 * 4:
            i = (a - 0x100c02c0) // 4
            ch, off = divmod(i, 65536)
            return struct.unpack('<I', struct.pack('<f', self.stat[ch].ravel()[off]))[0]
        raise Exception('rd32 %08x' % a)

    def wr32(self, a, v):
        if self.stack_base <= a < self.stack_base + len(self.stack_area):
            o = a - self.stack_base
            struct.pack_into('<I', self.stack_area, o, v & 0xffffffff)
            return
        if 0x10327860 <= a < 0x10327860 + 3 * 256 * 4:
            i = (a - 0x10327860) // 4
            ch, off = divmod(i, 256)
            self.table[ch, off] = struct.unpack('<f', struct.pack('<I', v & 0xffffffff))[0]
            return
        raise Exception('wr32 %08x' % a)

    def rdf32(self, a):
        return struct.unpack('<f', struct.pack('<I', self.rd32(a)))[0]

    def wrf32(self, a, v):
        self.wr32(a, struct.unpack('<I', struct.pack('<f', v))[0])

    def rd8(self, a):
        if 0x1006921c == a:
            return 0x01
        if 0x100c02c0 <= a < 0x100c02c0 + 3 * 65536 * 4:
            return self.rd32(a & ~3) >> (8 * (a & 3)) & 0xff
        if 0x100c0000 <= a < 0x100c0000 + 0x40000:
            return self.rd32(a & ~3) >> (8 * (a & 3)) & 0xff
        raise Exception('rd8 %08x' % a)

    def wr8(self, a, v):
        if self.stack_base <= a < self.stack_base + len(self.stack_area):
            self.stack_area[a - self.stack_base] = v & 0xff
            return
        raise Exception('wr8 %08x' % a)

    def push32(self, v):
        self.esp -= 4
        self.wr32(self.esp, v)

    def pop32(self):
        v = self.rd32(self.esp)
        self.esp += 4
        return v

    # --- flags ---
    def set_flags(self, res, a=None, b=None, is_test=False):
        r = res & 0xffffffff
        self.ZF = 1 if r == 0 else 0
        self.SF = 1 if r & 0x80000000 else 0
        self.PF = 1 if bin(r & 0xff).count('1') % 2 == 0 else 0
        if is_test:
            self.CF = 0
            self.OF = 0
        else:
            self.CF = 1 if a < b else 0   # unsigned borrow
            sa = a - (1 << 32) if a & 0x80000000 else a
            sb = b - (1 << 32) if b & 0x80000000 else b
            sr = sa - sb
            self.OF = 1 if sr < -(1 << 31) or sr >= (1 << 31) else 0

    def jcc(self, m, target):
        if m == 'jmp':
            return target
        cond = {
            'je': self.ZF == 1, 'jne': self.ZF == 0,
            'jp': self.PF == 1, 'jnp': self.PF == 0,
            'jb': self.CF == 1, 'jae': self.CF == 0,
            'ja': self.CF == 0 and self.ZF == 0, 'jbe': self.CF == 1 or self.ZF == 1,
            'jl': self.SF != self.OF, 'jge': self.SF == self.OF,
            'jle': self.ZF == 1 or self.SF != self.OF, 'jg': self.ZF == 0 and self.SF == self.OF,
            'js': self.SF == 1, 'jns': self.SF == 0,
        }[m]
        return target if cond else None

    def x87cmp(self, op):
        a = self.st[0]
        self.st.pop(0)
        if a < op:
            self.CF, self.ZF, self.PF = 1, 0, 0
        elif a == op:
            self.CF, self.ZF, self.PF = 0, 1, 0
        else:
            self.CF, self.ZF, self.PF = 0, 0, 0

    # --- operand parsing ---
    def regval(self, tok):
        t = tok.lstrip('%')
        if t in self.reg:
            return self.reg[t]
        raise Exception('reg ' + tok)

    def memaddr(self, expr):
        # forms: 0x38(%esp,%ebx,4), (%eax), 0x100c02c0(,%ecx,4), 0x100c02c0
        expr = expr.strip()
        m = re.match(r'^(0x[0-9a-f]+)?\((%?[a-z0-9]+)?(?:,(%?[a-z0-9]+),(\d+))?\)$', expr)
        if m:
            disp = int(m.group(1), 16) if m.group(1) else 0
            base = self.regval(m.group(2)) if m.group(2) else 0
            idx = self.regval(m.group(3)) if m.group(3) else 0
            sc = int(m.group(4)) if m.group(4) else 1
            a = disp + base + idx * sc
            return a
        if re.match(r'^0x[0-9a-f]+$', expr):
            return int(expr, 16)
        raise Exception('mem ' + expr)

    def val(self, tok, size=32):
        tok = tok.strip()
        if tok.startswith('%'):
            return self.regval(tok)
        if tok.startswith('$'):
            return int(tok[1:].replace('0x', ''), 16) if tok[1:].startswith('0x') else int(tok[1:])
        a = self.memaddr(tok)
        if size == 32:
            return self.rd32(a)
        if size == 8:
            return self.rd8(a)
        raise Exception('size')

    def run(self, start, limit=50_000_000):
        ip = start
        while ip in self.code:
            mnem, ops = self.code[ip]
            self.instrs += 1
            if self.instrs > limit:
                raise Exception('limit')
            nxt = None
            o = [x.strip() for x in ops.split(',')] if ops else []
            if mnem in ('jmp', 'je', 'jne', 'jp', 'jnp', 'jb', 'jae', 'ja', 'jbe', 'jl', 'jge', 'jle', 'jg', 'js', 'jns'):
                tgt = int(o[0], 16)
                r = self.jcc(mnem, tgt)
                nxt = r if r is not None else ip + self.size(ip)
            elif mnem == 'call':
                tgt = int(o[0], 16)
                if tgt == 0x10006fb8:      # ftol
                    v = self.st.pop(0)
                    self.reg['eax'] = int(v) & 0xffffffff
                    nxt = ip + self.size(ip)
                elif tgt == 0x10006f70:    # stack probe / alloca helper
                    nxt = ip + self.size(ip)
                else:
                    raise Exception('call %x' % tgt)
            elif mnem == 'ret':
                return
            elif mnem == 'mov':
                if o[0].startswith('%'):
                    v = self.val(o[1])
                    self.reg[o[0][1:]] = v & 0xffffffff
                else:
                    a = self.memaddr(o[0])
                    v = self.val(o[1])
                    self.wr32(a, v & 0xffffffff)
            elif mnem == 'movl':
                a = self.memaddr(o[0])
                v = self.val(o[1])
                self.wr32(a, v & 0xffffffff)
            elif mnem in ('movsbl',):
                a = self.memaddr(o[1])
                b = self.rd8(a)
                if b & 0x80:
                    b -= 256
                self.reg[o[0][1:]] = b & 0xffffffff
            elif mnem in ('movzwl',):
                a = self.memaddr(o[1])
                self.reg[o[0][1:]] = self.rd8(a) | (self.rd8(a + 1) << 8)
            elif mnem in ('movzbl',):
                a = self.memaddr(o[1])
                self.reg[o[0][1:]] = self.rd8(a)
            elif mnem == 'xor':
                v = self.val(o[1])
                dst = o[0][1:]
                self.reg[dst] = (self.reg[dst] ^ v) & 0xffffffff
                self.set_flags(self.reg[dst], 0, 0, is_test=True)
            elif mnem == 'and':
                if o[0].startswith('%'):
                    v = self.val(o[1])
                    self.reg[o[0][1:]] &= v
                    self.set_flags(self.reg[o[0][1:]], 0, 0, is_test=True)
                else:
                    a = self.memaddr(o[0])
                    self.wr32(a, self.rd32(a) & self.val(o[1]))
            elif mnem == 'test':
                a = self.val(o[0])
                b = self.val(o[1])
                self.set_flags(a & b, 0, 0, is_test=True)
            elif mnem == 'cmp':
                a = self.val(o[0])
                b = self.val(o[1])
                self.set_flags(a - b, a, b)
            elif mnem == 'add':
                if o[0].startswith('%'):
                    a = self.reg[o[0][1:]]
                    r = a + self.val(o[1])
                    self.reg[o[0][1:]] = r & 0xffffffff
                    self.set_flags(r, a, (-self.val(o[1])) & 0xffffffff)
            elif mnem == 'sub':
                a = self.reg[o[0][1:]]
                b = self.val(o[1])
                r = a - b
                self.reg[o[0][1:]] = r & 0xffffffff
                self.set_flags(r, a, b)
            elif mnem == 'inc':
                if o[0].startswith('%'):
                    self.reg[o[0][1:]] = (self.reg[o[0][1:]] + 1) & 0xffffffff
                else:
                    a = self.memaddr(o[0])
                    self.wr32(a, (self.rd32(a) + 1) & 0xffffffff)
            elif mnem == 'dec':
                self.reg[o[0][1:]] = (self.reg[o[0][1:]] - 1) & 0xffffffff
            elif mnem == 'shl':
                if o[0].startswith('%'):
                    self.reg[o[0][1:]] = (self.reg[o[0][1:]] << int(o[1])) & 0xffffffff
                else:
                    a = self.memaddr(o[0])
                    self.wr32(a, (self.rd32(a) << int(o[1])) & 0xffffffff)
            elif mnem == 'shr':
                self.reg[o[0][1:]] >>= int(o[1])
            elif mnem == 'lea':
                a = self.memaddr(o[1])
                self.reg[o[0][1:]] = a & 0xffffffff
            elif mnem == 'push':
                self.push32(self.val(o[0]))
            elif mnem == 'pop':
                self.reg[o[0][1:]] = self.pop32()
            elif mnem == 'nop':
                pass
            elif mnem == 'rep stos':
                # %eax value, %ecx count, %edi dest
                n = self.reg['ecx']
                dst = self.reg['edi']
                v = self.reg['eax']
                if 'byte' in ops or 'stos %al' in ('stos ' + ops):
                    pass
                # determine size by ops text
                raise Exception('rep stos needs size: ' + ops)
            elif mnem == 'stos':
                pass
            elif mnem.startswith('f'):
                self.fpu(mnem, o)
            else:
                raise Exception('mnem ' + mnem + ' ' + ops)
            ip = nxt if nxt is not None else ip + self.size(ip)
        raise Exception('fell off at %x' % ip)

    def fpu(self, mnem, o):
        if mnem == 'flds':
            self.st.insert(0, float(self.rdf32(self.memaddr(o[0]))))
        elif mnem == 'fld':
            t = o[0]
            if t == '%st(0)' or t == '%st':
                self.st.insert(0, self.st[0])
            else:
                i = int(t.strip('%st()'))
                self.st.insert(0, self.st[i - 1] if i else self.st[0])
        elif mnem == 'fsts':
            self.wrf32(self.memaddr(o[0]), self.st[0])
        elif mnem == 'fstps':
            self.wrf32(self.memaddr(o[0]), self.st.pop(0))
        elif mnem == 'fstp':
            self.st.pop(0)
        elif mnem == 'fxch':
            n = 1
            if o:
                n = int(o[0].strip('%st()')) or 1
            self.st[0], self.st[n] = self.st[n], self.st[0]
        elif mnem == 'fadds':
            self.st[0] += float(self.rdf32(self.memaddr(o[0])))
        elif mnem == 'fsubs':
            self.st[0] -= float(self.rdf32(self.memaddr(o[0])))
        elif mnem == 'fmuls':
            self.st[0] *= float(self.rdf32(self.memaddr(o[0])))
        elif mnem == 'fmull':
            a = self.memaddr(o[0])
            v = struct.unpack('<d', struct.pack('<II', self.rd32(a), self.rd32(a + 4)))[0]
            self.st[0] *= v
        elif mnem == 'fdiv':
            a = self.st[1]
            self.st[0] = self.st[0] / a
            self.st.pop(1)
        elif mnem == 'fdivrl':
            a = self.memaddr(o[0])
            v = struct.unpack('<d', struct.pack('<II', self.rd32(a), self.rd32(a + 4)))[0]
            self.st[0] = v / self.st[0]
        elif mnem == 'fadd':
            self.st[0] += self.st[1]
        elif mnem == 'faddp':
            v = self.st.pop(0)
            self.st[0] += v
        elif mnem == 'fcoms':
            self.x87cmp(float(self.rdf32(self.memaddr(o[0]))))
        elif mnem in ('fcomp', 'fcomps', 'fcom'):
            if 's' in mnem and o:
                v = float(self.rdf32(self.memaddr(o[0])))
            elif o and (o[0].startswith('%') or o[0].startswith('0x') or '(' in o[0]):
                v = self.st[1] if o[0].startswith('%st(') else float(self.rdf32(self.memaddr(o[0])))
            else:
                v = self.st[1]
            self.st.pop(1)          # drop the operand copy
            self.x87cmp(v)
            if mnem == 'fcomp':
                self.st.pop(0)
        elif mnem == 'fcompp':
            a, b = self.st[0], self.st[1]
            self.st.pop(0)
            self.st.pop(0)
            if a < b:
                self.CF, self.ZF, self.PF = 1, 0, 0
            elif a == b:
                self.CF, self.ZF, self.PF = 0, 1, 0
            else:
                self.CF, self.ZF, self.PF = 0, 0, 0
        elif mnem == 'fildl':
            self.st.insert(0, float(struct.unpack('<i', struct.pack('<I', self.rd32(self.memaddr(o[0]))))[0]))
        elif mnem == 'filds':
            a = self.memaddr(o[0])
            self.st.insert(0, float(struct.unpack('<h', struct.pack('<H', self.rd8(a) | (self.rd8(a + 1) << 8)))[0]))
        else:
            raise Exception('fpu ' + mnem + ' ' + str(o))

    def size(self, ip):
        return 1


if __name__ == '__main__':
    print('emulator module')
