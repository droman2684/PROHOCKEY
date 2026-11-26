"""Linear 68000 disassembly of a ROM range (read-only). Usage: disasm_at.py rom start [count]"""
import sys, capstone
b = open(sys.argv[1], 'rb').read()
start = int(sys.argv[2], 16); n = int(sys.argv[3]) if len(sys.argv) > 3 else 60
md = capstone.Cs(capstone.CS_ARCH_M68K, capstone.CS_MODE_BIG_ENDIAN | capstone.CS_MODE_M68K_000)
md.skipdata = True
for i, ins in enumerate(md.disasm(b[start:start + n * 10], start)):
    if i >= n: break
    print("%06X  %-10s %s" % (ins.address, ins.mnemonic, ins.op_str))
