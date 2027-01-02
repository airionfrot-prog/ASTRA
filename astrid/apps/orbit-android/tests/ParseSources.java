import javax.tools.*;
import com.sun.source.util.JavacTask;
import java.nio.file.*;
import java.util.*;
public final class ParseSources {
 public static void main(String[] args)throws Exception {
  var compiler=ToolProvider.getSystemJavaCompiler();var diag=new DiagnosticCollector<JavaFileObject>();
  var files=new ArrayList<java.io.File>();for(String a:args){try(var paths=Files.walk(Path.of(a))){paths.filter(p->p.toString().endsWith(".java")).forEach(p->files.add(p.toFile()));}}
  try(var fm=compiler.getStandardFileManager(diag,null,java.nio.charset.StandardCharsets.UTF_8)){
   JavacTask task=(JavacTask)compiler.getTask(null,fm,diag,List.of("-proc:none","--source","17"),null,fm.getJavaFileObjectsFromFiles(files));
   int parsed=0;for(var unit:task.parse())parsed++;
   for(var d:diag.getDiagnostics())if(d.getKind()==Diagnostic.Kind.ERROR)throw new AssertionError(d);
   System.out.println("Java syntax parsed: "+parsed+" files; Android SDK type check not performed");
  }
 }
}
