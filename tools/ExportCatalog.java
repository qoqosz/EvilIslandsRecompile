// Ghidra post-script: export function catalog + imports to JSON.
//@category EvilIslands
import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.*;
import ghidra.program.model.address.Address;
import java.io.*;
import java.util.*;

public class ExportCatalog extends GhidraScript {
    String esc(String s) {
        if (s == null) return "";
        return s.replace("\\", "\\\\").replace("\"", "\\\"").replace("\n", "\\n");
    }

    @Override
    public void run() throws Exception {
        String out = System.getenv("EI_OUT");
        if (out == null) out = getScriptArgs().length > 0 ? getScriptArgs()[0] : "/tmp/catalog.json";
        StringBuilder sb = new StringBuilder();
        FunctionManager fm = currentProgram.getFunctionManager();
        sb.append("{\n\"program\": \"").append(esc(currentProgram.getName())).append("\",\n");
        sb.append("\"imageBase\": \"").append(currentProgram.getImageBase()).append("\",\n");
        sb.append("\"functions\": [\n");
        boolean first = true;
        for (Function f : fm.getFunctions(true)) {
            if (!first) sb.append(",\n");
            first = false;
            sb.append("  {\"name\": \"").append(esc(f.getName()))
              .append("\", \"entry\": \"").append(f.getEntryPoint())
              .append("\", \"size\": ").append(f.getBody().getNumAddresses())
              .append(", \"thunk\": ").append(f.isThunk())
              .append(", \"external\": ").append(f.isExternal())
              .append(", \"namespace\": \"").append(esc(f.getParentNamespace().getName()))
              .append("\", \"sig\": \"").append(esc(f.getPrototypeString(false, false)))
              .append("\"}");
        }
        sb.append("\n],\n\"symbols\": [\n");
        first = true;
        for (Symbol s : currentProgram.getSymbolTable().getAllSymbols(true)) {
            if (s.isDynamic()) continue;
            if (!first) sb.append(",\n");
            first = false;
            sb.append("  {\"name\": \"").append(esc(s.getName()))
              .append("\", \"addr\": \"").append(s.getAddress())
              .append("\", \"type\": \"").append(s.getSymbolType())
              .append("\", \"ns\": \"").append(esc(s.getParentNamespace().getName()))
              .append("\"}");
        }
        sb.append("\n]\n}\n");
        try (Writer w = new OutputStreamWriter(new FileOutputStream(out), "UTF-8")) {
            w.write(sb.toString());
        }
        println("ExportCatalog wrote " + out);
    }
}
