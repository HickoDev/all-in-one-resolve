using System;
using System.Diagnostics;
using System.IO;
using System.Windows.Forms;
using System.Reflection;

[assembly: AssemblyTitle("All in One")]
[assembly: AssemblyDescription("Open the local All in One companion for DaVinci Resolve")]
[assembly: AssemblyVersion("1.1.0.0")]

internal static class Launcher
{
    [STAThread]
    static int Main(string[] args)
    {
        var basePath = Path.Combine(Environment.GetFolderPath(
            Environment.SpecialFolder.LocalApplicationData), "AllInOneResolve");
        string python = Path.Combine(basePath, @"runtime\Scripts\pythonw.exe");
        string main = Path.Combine(basePath, @"app\main.py");
        if (!File.Exists(python) || !File.Exists(main))
        {
            MessageBox.Show("Extract the All in One kit and run Install.cmd first.", "All in One");
            return 2;
        }
        try
        {
            bool verify = args.Length == 1 && args[0] == "--verify";
            var launch = new ProcessStartInfo {
                FileName = python, Arguments = "-Es -X utf8 \"" + main + "\"" + (verify ? " --verify" : ""),
                WorkingDirectory = basePath, UseShellExecute = false, CreateNoWindow = true
            };
            launch.EnvironmentVariables.Remove("QT_PLUGIN_PATH");
            launch.EnvironmentVariables.Remove("QT_QPA_PLATFORM_PLUGIN_PATH");
            using (var child = Process.Start(launch))
            {
                if (!verify) return 0;
                child.WaitForExit();
                return child.ExitCode;
            }
        }
        catch (Exception e)
        {
            MessageBox.Show("Could not launch All in One. Run Install.cmd to repair.\n" + e.Message, "All in One");
            return 1;
        }
    }
}
