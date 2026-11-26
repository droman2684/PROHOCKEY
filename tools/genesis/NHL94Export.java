// Ghidra post-script: export function list, hardware/RAM xrefs, and decompiled C.
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.*;
import ghidra.program.model.address.*;
import java.io.*;
import java.util.*;

public class NHL94Export extends GhidraScript {
    public void run() throws Exception {
        String out = getScriptArgs()[0];
        FunctionManager fm = currentProgram.getFunctionManager();
        ReferenceManager rm = currentProgram.getReferenceManager();
        try (PrintWriter fl = new PrintWriter(new FileWriter(out + "/functions.tsv"))) {
            fl.println("entry\tname\tbytes\tcallers\tcallees");
            for (Function f : fm.getFunctions(true)) {
                fl.printf("%08X\t%s\t%d\t%d\t%d%n", f.getEntryPoint().getOffset(), f.getName(),
                    f.getBody().getNumAddresses(), f.getCallingFunctions(monitor).size(), f.getCalledFunctions(monitor).size());
            }
        }
        // RAM usage: which functions read/write each RAM address
        TreeMap<Long, TreeSet<String>> ram = new TreeMap<>();
        AddressSet ramSet = new AddressSet(toAddr(0xFF0000L), toAddr(0xFFFFFFL));
        ramSet.add(toAddr(0xFFFF0000L), toAddr(0xFFFFFFFFL));
        for (Address a : rm.getReferenceDestinationIterator(ramSet, true)) {
            long off = a.getOffset() & 0xFFFFFF;
            for (Reference r : rm.getReferencesTo(a)) {
                Function f = fm.getFunctionContaining(r.getFromAddress());
                String fn = f == null ? "?" : String.format("%08X", f.getEntryPoint().getOffset());
                ram.computeIfAbsent(off, k -> new TreeSet<>()).add(fn + (r.getReferenceType().isWrite() ? ":W" : ":R"));
            }
        }
        try (PrintWriter rw = new PrintWriter(new FileWriter(out + "/ram_xrefs.tsv"))) {
            rw.println("ram\tnrefs\tfunctions");
            for (Map.Entry<Long, TreeSet<String>> e : ram.entrySet())
                rw.printf("%06X\t%d\t%s%n", e.getKey(), e.getValue().size(), String.join(",", e.getValue()));
        }
        DecompInterface di = new DecompInterface();
        di.openProgram(currentProgram);
        try (PrintWriter dc = new PrintWriter(new FileWriter(out + "/decompiled.c"))) {
            for (Function f : fm.getFunctions(true)) {
                if (monitor.isCancelled()) break;
                DecompileResults r = di.decompileFunction(f, 60, monitor);
                dc.printf("%n// ==== %08X %s ====%n", f.getEntryPoint().getOffset(), f.getName());
                if (r != null && r.decompileCompleted()) dc.println(r.getDecompiledFunction().getC());
                else dc.println("// decompile failed");
            }
        }
        println("exported " + fm.getFunctionCount() + " functions");
    }
}
