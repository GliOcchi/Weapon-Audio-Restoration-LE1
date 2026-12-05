using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Runtime.Loader;
using System.Text.Json;
using System.Threading.Tasks;
using LegendaryExplorerCore;
using LegendaryExplorerCore.Compression;
using LegendaryExplorerCore.Packages;
using LegendaryExplorerCore.Packages.CloningImportingAndRelinking;
using LegendaryExplorerCore.Unreal;
using LegendaryExplorerCore.Unreal.BinaryConverters;
using LegendaryExplorerCore.Sound.ISACT;

internal static class BuildShotVariants
{
    private const string Avenger = "c_warp_asla_fire";
    private const string Lancer = "c_warp_lancer_fire";
    private const string SourceRoute = "WARP_warp_asla_";
    private const string LancerRoute = "WARP_warp_lancer_";

    public static void Main(string[] args)
    {
        var libraries = args[0];
        AssemblyLoadContext.Default.Resolving += (context, name) =>
        {
            var file = Path.Combine(libraries, name.Name + ".dll");
            return File.Exists(file) ? context.LoadFromAssemblyPath(file) : null;
        };
        Run(libraries, args[1], args[2], args[3]);
    }

    private static void Run(string libraries, string gameRoot, string work, string modRoot)
    {
        LegendaryExplorerCoreLib.InitLib(TaskScheduler.Default, Console.Error.WriteLine, null, new[] { MEGame.LE1 }, false);
        OodleHelper.LoadOodleDll(Path.Combine(libraries, "oo2core_8_win64.dll"));
        using var json = JsonDocument.Parse(File.ReadAllText(Path.Combine(work, "rendered.json")));
        var jobs = json.RootElement.EnumerateArray().ToDictionary(item => item.GetProperty("bank").GetString()!);
        if (jobs.Count != 5 && jobs.Count != 77) throw new InvalidDataException("Unexpected source roster");
        var paths = Directory.GetFiles(modRoot, "WAR_PlayerRouting*.pcc", SearchOption.AllDirectories);
        if (paths.Length != 4) throw new InvalidDataException($"Expected four packaged routing variants, got {paths.Length}");
        var audio = Directory.GetFiles(modRoot, "WAR_PlayerAudio.pcc", SearchOption.AllDirectories).Single();
        BuildAudio(audio, work, gameRoot, jobs);
        foreach (var path in paths) BuildRouting(path);
    }

    private static void BuildAudio(string path, string work, string gameRoot, Dictionary<string, JsonElement> jobs)
    {
        using var pkg = MEPackageHandler.OpenMEPackage(path, forceLoadFromDisk: true);
        var cues = pkg.Exports.Where(e => e.ClassName == "SoundCue").ToArray();
        if (cues.Length != 37) throw new InvalidDataException("Expected 37 WAR cues");
        var originals = Snapshot(pkg);
        using var cache = new PackageCache();
        var classImport = EntryImporter.EnsureClassIsInFile(pkg, "SoundNodeRandom", new RelinkerOptionsPackage(cache), gameRoot);
        if (classImport is not ImportEntry || classImport.InstancedFullPath != "Engine.SoundNodeRandom")
            throw new InvalidDataException("Could not reference LE1's native SoundNodeRandom");

        var expected = new Dictionary<string, string[]>();
        var changed = new HashSet<string>();
        var untouchedWaves = pkg.Exports.Where(e => e.ClassName == "SoundNodeWave")
            .ToDictionary(e => e.ObjectName.Name.Split(':')[0], e => e);
        var baseCue = pkg.FindExport(Avenger);
        var baseAttenuation = Child(pkg, baseCue, "FirstNode");
        var baseWave = Children(pkg, baseAttenuation).Single();
        var lancerCue = Clone(baseCue, Lancer);
        var lancerAttenuation = Clone(baseAttenuation, "SoundNodeAttenuation");
        lancerAttenuation.idxLink = lancerCue.UIndex;
        ObjectProperty(lancerCue, "FirstNode", lancerAttenuation.UIndex);
        var lancerWaves = Enumerable.Range(1, 3)
            .Select(i => AddWave(baseWave, work, $"warp_lancer_{i}", jobs[$"warp_lancer_{i}"])).ToArray();
        AddRandom(pkg, lancerCue, lancerAttenuation, lancerWaves, classImport);
        expected.Add(Lancer, lancerWaves.Select(e => e.InstancedFullPath).ToArray());

        foreach (var cue in cues)
        {
            var attenuation = Child(pkg, cue, "FirstNode");
            var wave = Children(pkg, attenuation).Single();
            var bank = wave.ObjectName.Name.Split(':')[0];
            if (wave != untouchedWaves[bank]) throw new InvalidDataException("Unexpected cue-to-wave graph");
            if (!jobs.ContainsKey(bank + "_low")) continue;
            var takes = new[] { wave, AddWave(wave, work, bank + "_low", jobs[bank + "_low"]),
                                AddWave(wave, work, bank + "_high", jobs[bank + "_high"]) };
            AddRandom(pkg, cue, attenuation, takes, classImport);
            changed.Add(attenuation.InstancedFullPath);
            expected.Add(cue.InstancedFullPath, takes.Select(e => e.InstancedFullPath).ToArray());
        }
        if (expected.Count != (jobs.Count == 5 ? 2 : 38)) throw new InvalidDataException("Incomplete audio coverage");
        pkg.Save(path);

        using var saved = MEPackageHandler.OpenMEPackage(path, forceLoadFromDisk: true);
        CheckOriginals(saved, originals, changed);
        foreach (var (cue, takes) in expected)
        {
            var node = Children(saved, Child(saved, saved.FindExport(cue), "FirstNode")).Single();
            if (node.ClassName != "SoundNodeRandom" || !node.GetProperty<BoolProperty>("bRandomizeWithoutReplacement").Value ||
                !node.GetProperty<ArrayProperty<FloatProperty>>("Weights").Select(w => w.Value).SequenceEqual(new[] { 1f, 1f, 1f }) ||
                !Children(saved, node).Select(e => e.InstancedFullPath).SequenceEqual(takes))
                throw new InvalidDataException($"Incorrect saved random graph {cue}");
        }
        foreach (var (bank, job) in jobs)
        {
            var eventName = job.GetProperty("eventName").GetString();
            var name = bank + ":" + eventName;
            var wave = saved.FindExport(name) ?? throw new InvalidDataException($"Missing saved wave {name}");
            if (!ObjectBinary.From<SoundNodeWave>(wave).RawData.SequenceEqual(File.ReadAllBytes(Path.Combine(work, "pairs", bank + ".bin"))))
                throw new InvalidDataException($"Saved ISACT mismatch {name}");
        }
        Console.WriteLine($"AUDIO_OK {expected.Count} cues with three takes, {jobs.Count} new ISACT pairs, {originals.Count - changed.Count} identical existing exports");
    }

    private static void AddRandom(IMEPackage pkg, ExportEntry cue, ExportEntry attenuation, ExportEntry[] waves, IEntry classEntry)
    {
        if (attenuation.ClassName != "SoundNodeAttenuation" || waves.Any(w => w.ClassName != "SoundNodeWave"))
            throw new InvalidDataException("Unexpected cue graph classes");
        var children = new ArrayProperty<ObjectProperty>(waves.Select(w => new ObjectProperty(w.UIndex)), "ChildNodes");
        var weights = new ArrayProperty<FloatProperty>(waves.Select(_ => new FloatProperty(1f)), "Weights");
        var properties = new PropertyCollection { children, weights, new BoolProperty(true, "bRandomizeWithoutReplacement") };
        var random = new ExportEntry(pkg, cue, "ShotRandom", properties: properties)
        {
            Class = classEntry,
            ObjectFlags = attenuation.ObjectFlags,
        };
        pkg.AddExport(random);
        attenuation.WriteProperty(new ArrayProperty<ObjectProperty>(new[] { new ObjectProperty(random.UIndex) }, "ChildNodes"));
    }

    private static ExportEntry AddWave(ExportEntry original, string work, string bank, JsonElement job)
    {
        var name = bank + ":" + job.GetProperty("eventName").GetString();
        var wave = Clone(original, name);
        var bytes = File.ReadAllBytes(Path.Combine(work, "pairs", bank + ".bin"));
        var pair = ISACTHelper.GetPairedBanks(bytes);
        if (pair.ICBBank == null || pair.ISBBank == null) throw new InvalidDataException($"Invalid ISACT pair {bank}");
        var binary = ObjectBinary.From<SoundNodeWave>(wave);
        binary.RawData = bytes;
        wave.WriteBinary(binary);
        wave.WriteProperty(new FloatProperty((float)job.GetProperty("frames").GetInt32() / job.GetProperty("rate").GetInt32(), "Duration"));
        return wave;
    }

    private static void BuildRouting(string path)
    {
        using var pkg = MEPackageHandler.OpenMEPackage(path, forceLoadFromDisk: true);
        var originals = Snapshot(pkg);
        var cue = pkg.Imports.Single(i => i.InstancedFullPath == "WAR_PlayerAudio." + Avenger);
        var lancer = new ImportEntry(pkg, cue) { ObjectName = Lancer };
        pkg.AddImport(lancer);
        var changed = new Dictionary<int, ExportEntry>();
        var source = pkg.FindExport(SourceRoute + "Appearance");
        var cloned = Clone(source, LancerRoute + "Appearance");
        var props = cloned.GetProperties();
        var specs = props.GetProp<ArrayProperty<StructProperty>>("m_vfxSpecs");
        foreach (var spec in specs)
        {
            var vfxRef = spec.Properties.GetProp<ObjectProperty>("m_appearance");
            var originalVfx = pkg.GetUExport(vfxRef.Value);
            if (!changed.TryGetValue(originalVfx.UIndex, out var vfx))
            {
                var originalMuzzle = Child(pkg, originalVfx, "vfxMuzzleFlash");
                var muzzle = Clone(originalMuzzle, originalMuzzle.ObjectName.Name.Replace(SourceRoute, LancerRoute));
                ObjectProperty(muzzle, "oSoundCue", lancer.UIndex);
                vfx = Clone(originalVfx, originalVfx.ObjectName.Name.Replace(SourceRoute, LancerRoute));
                ObjectProperty(vfx, "vfxMuzzleFlash", muzzle.UIndex);
                changed.Add(originalVfx.UIndex, vfx);
            }
            vfxRef.Value = vfx.UIndex;
        }
        cloned.WriteProperties(props);
        if (changed.Count != 6 || pkg.ExportCount != originals.Count + 13) throw new InvalidDataException("Unexpected Lancer route size");
        pkg.Save(path);

        using var saved = MEPackageHandler.OpenMEPackage(path, forceLoadFromDisk: true);
        CheckOriginals(saved, originals, new HashSet<string>());
        var appearance = saved.FindExport(LancerRoute + "Appearance");
        var newSpecs = appearance.GetProperty<ArrayProperty<StructProperty>>("m_vfxSpecs");
        foreach (var spec in newSpecs)
        {
            var vfx = saved.GetUExport(spec.Properties.GetProp<ObjectProperty>("m_appearance").Value);
            var muzzle = Child(saved, vfx, "vfxMuzzleFlash");
            var target = saved.GetEntry(muzzle.GetProperty<ObjectProperty>("oSoundCue").Value);
            if (target.InstancedFullPath != "WAR_PlayerAudio." + Lancer) throw new InvalidDataException("Misrouted Lancer muzzle");
        }
        Console.WriteLine($"ROUTING_OK {path} six Lancer cues and {originals.Count} identical existing exports");
    }

    private static ExportEntry Clone(ExportEntry original, string name)
    {
        var clone = EntryCloner.CloneEntry(original);
        clone.ObjectName = new NameReference(name);
        clone.SetForcedExportFlag(false);
        return clone;
    }

    private static ExportEntry Child(IMEPackage pkg, ExportEntry parent, string name) =>
        pkg.GetUExport(parent.GetProperty<ObjectProperty>(name).Value);

    private static IEnumerable<ExportEntry> Children(IMEPackage pkg, ExportEntry parent) =>
        parent.GetProperty<ArrayProperty<ObjectProperty>>("ChildNodes").Select(p => pkg.GetUExport(p.Value));

    private static void ObjectProperty(ExportEntry entry, string name, int value) => entry.WriteProperty(new ObjectProperty(value, name));

    private static Dictionary<string, byte[]> Snapshot(IMEPackage pkg) =>
        pkg.Exports.ToDictionary(e => e.InstancedFullPath, e => e.Data);

    private static void CheckOriginals(IMEPackage pkg, Dictionary<string, byte[]> originals, HashSet<string> changed)
    {
        foreach (var (name, bytes) in originals)
        {
            var saved = pkg.FindExport(name) ?? throw new InvalidDataException($"Missing original export {name}");
            if (!changed.Contains(name) && !saved.Data.SequenceEqual(bytes)) throw new InvalidDataException($"Unrelated export changed {name}");
        }
    }
}
