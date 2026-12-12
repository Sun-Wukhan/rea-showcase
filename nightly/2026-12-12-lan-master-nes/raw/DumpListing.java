import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.*;
import ghidra.program.model.address.*;
import java.io.*;
public class DumpListing extends GhidraScript {
  public void run() throws Exception {
    String[] args = getScriptArgs();
    PrintWriter out = new PrintWriter(new FileWriter(args[0]));
    Listing listing = currentProgram.getListing();
    InstructionIterator it = listing.getInstructions(true);
    int n = 0;
    while (it.hasNext() && n < 30000) { Instruction ins = it.next(); out.println(ins.getAddress() + "  " + ins.toString()); n++; }
    out.println("TOTAL_INSTRUCTIONS_SHOWN=" + n);
    for (Function f : listing.getFunctions(true)) out.println("FUNCTION " + f.getEntryPoint() + " " + f.getName());
    out.close();
  }
}
