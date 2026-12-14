import com.google.gson.Gson;
import ghidra.app.script.GhidraScript;
import ghidra.program.model.mem.MemoryBlock;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.*;

public class Inventory extends GhidraScript {
    @Override
    public void run() throws Exception {
        var info = Map.of("format", currentProgram.getExecutableFormat(),
                          "language", currentProgram.getLanguageID().toString(),
                          "bits", currentProgram.getDefaultPointerSize() * 8,
                          "endian", currentProgram.getLanguage().isBigEndian() ? "big" : "little");
        var blocks = new ArrayList<Map<String, Object>>();
        for (MemoryBlock block : currentProgram.getMemory().getBlocks()) {
            if (blocks.size() >= 4096) throw new IllegalArgumentException("Block limit");
            blocks.add(Map.of("name", block.getName(), "bytes", block.getSize(),
                              "initialized", block.isInitialized()));
        }
        Files.writeString(Path.of("result.json"), new Gson().toJson(
            Map.of("ghidra_program", List.of(info), "ghidra_memory_map", blocks)));
    }
}
