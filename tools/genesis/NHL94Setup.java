// Ghidra pre-script: Genesis memory map + vector-table entry points.
// Read-only against the ROM file (Ghidra imports a copy into its own project).
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.*;
import ghidra.program.model.mem.*;
import ghidra.program.model.symbol.*;

public class NHL94Setup extends GhidraScript {
    void blk(String name, long start, long len, boolean vol) throws Exception {
        Memory m = currentProgram.getMemory();
        Address a = toAddr(start);
        if (m.getBlock(a) != null) return;
        MemoryBlock b = m.createUninitializedBlock(name, a, len, false);
        b.setRead(true); b.setWrite(true); b.setVolatile(vol);
    }
    void lbl(long a, String n) throws Exception {
        currentProgram.getSymbolTable().createLabel(toAddr(a), n, SourceType.USER_DEFINED);
    }
    public void run() throws Exception {
        blk("Z80", 0xA00000L, 0x10000, true);
        blk("IO", 0xA10000L, 0x2000, true);
        blk("VDP", 0xC00000L, 0x20, true);
        blk("RAM", 0xFF0000L, 0x10000, false);
        lbl(0xA10003L, "IO_PAD1_DATA"); lbl(0xA10005L, "IO_PAD2_DATA");
        lbl(0xA10009L, "IO_PAD1_CTRL"); lbl(0xA1000BL, "IO_PAD2_CTRL");
        lbl(0xA11100L, "Z80_BUSREQ"); lbl(0xA11200L, "Z80_RESET");
        lbl(0xC00000L, "VDP_DATA"); lbl(0xC00004L, "VDP_CTRL"); lbl(0xC00008L, "VDP_HV");
        String[] vn = {"","Reset","BusError","AddressError","IllegalInsn","ZeroDivide","CHK","TRAPV","Privilege","Trace","LineA","LineF"};
        Memory m = currentProgram.getMemory();
        java.util.HashSet<Long> done = new java.util.HashSet<>();
        for (int i = 1; i < 64; i++) {
            long t = m.getInt(toAddr(i * 4)) & 0xFFFFFFFFL;
            if (t >= 0x200000L || t < 0x200 || done.contains(t)) continue;
            done.add(t);
            String n = i < vn.length ? vn[i] : (i == 30 ? "VBlankInt" : i == 28 ? "HBlankInt" : i >= 32 && i < 48 ? "Trap" + (i - 32) : "Vec" + i);
            createFunction(toAddr(t), n);
            disassemble(toAddr(t));
        }
        createDWord(toAddr(0));
    }
}
