// Write the CN6 text of each .fgx next to it, using CivNexus6's own loader and exporter without its window.
// Built and run by fgx_to_cn6.sh. On Windows use "CivNexus6.exe export <file.fgx>" instead.
using System;
using System.Globalization;
using System.IO;
using System.Reflection;
using System.Runtime.Serialization;
using System.Threading;
using Firaxis.Granny;
using Firaxis.IO;
using Firaxis.Utility;

internal static class FgxToCn6
{
    private static int Main(string[] args)
    {
        Thread.CurrentThread.CurrentCulture = CultureInfo.InvariantCulture;
        var nexus = Assembly.LoadFrom(Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "CivNexus6.exe"));
        const BindingFlags any = BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Static;
        // The exporter only asks the form for its name; the real constructor fails under Wine Mono.
        var formType = nexus.GetType("NexusBuddy.CivNexusSixApplicationForm", true);
        formType.GetField("form", any).SetValue(null, FormatterServices.GetUninitializedObject(formType));
        var export = nexus.GetType("NexusBuddy.FileOps.CN6FileOps", true).GetMethod("cn6Export", any);

        // The loader looks this service up; CivNexus6 registers it in the startup call that is skipped.
        Context.Add((IVirtualSpace)new VirtualSpace());
        var context = new GrannyContext();
        foreach (var path in args)
        {
            var file = context.LoadGrannyFile(path);
            file.Filename = path;
            export.Invoke(null, new object[] { file, 0 });
            Console.WriteLine("exported {0}: {1} mesh(es)", Path.GetFileName(path), file.Meshes.Count);
        }
        return 0;
    }
}
