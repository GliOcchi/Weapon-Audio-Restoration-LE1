using System.Reflection;
using System.Runtime.Loader;
using System.Text.Json;
using System.Collections;

try {
System.Globalization.CultureInfo.CurrentCulture = System.Globalization.CultureInfo.InvariantCulture;
var root = Path.GetFullPath(Path.Combine(AppContext.BaseDirectory, "../../../../../"));
var libraries = Environment.GetEnvironmentVariable("ME3_LIBRARIES") ?? Path.GetFullPath(Path.Combine(root, "../mem to M3TO/work/tools/M3"));
AssemblyLoadContext.Default.Resolving += (ctx, name) => File.Exists(Path.Combine(libraries, name.Name + ".dll")) ? ctx.LoadFromAssemblyPath(Path.Combine(libraries, name.Name + ".dll")) : null;
var assemblies = new[] {"LegendaryExplorerCore", "ME3TweaksCore", "ME3TweaksModManager"}.Select(n => AssemblyLoadContext.Default.LoadFromAssemblyPath(Path.Combine(libraries, n + ".dll"))).ToArray();
Type T(string name) => assemblies.Select(a => a.GetType(name)).FirstOrDefault(t => t != null) ?? throw new Exception("Type not found: " + name);
object Call(MethodInfo method, object? instance, params object?[] supplied) {
    var pars = method.GetParameters(); var vals = new object?[pars.Length];
    for (int i=0;i<vals.Length;i++) vals[i]=i<supplied.Length?supplied[i]:pars[i].DefaultValue;
    return method.Invoke(instance, vals)!;
}
void Save(string path, object value) { Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(path))!); File.WriteAllText(path, JsonSerializer.Serialize(value, new JsonSerializerOptions{WriteIndented=true})); }
if(args[0]=="il") {
    var method=T(args[1]).GetMethods(BindingFlags.Public|BindingFlags.NonPublic|BindingFlags.Static|BindingFlags.Instance).Single(m=>m.Name==args[2]);
    var codes=typeof(System.Reflection.Emit.OpCodes).GetFields().Where(f=>f.FieldType==typeof(System.Reflection.Emit.OpCode)).Select(f=>(System.Reflection.Emit.OpCode)f.GetValue(null)!).ToDictionary(c=>unchecked((ushort)c.Value));
    var data=method.GetMethodBody()!.GetILAsByteArray()!;int pos=0;
    while(pos<data.Length) {int offset=pos;ushort key=data[pos++];if(key==0xfe)key=(ushort)(0xfe00|data[pos++]);var code=codes[key];object? operand=null;int size=code.OperandType switch {System.Reflection.Emit.OperandType.InlineNone=>0,System.Reflection.Emit.OperandType.ShortInlineBrTarget or System.Reflection.Emit.OperandType.ShortInlineI or System.Reflection.Emit.OperandType.ShortInlineVar=>1,System.Reflection.Emit.OperandType.InlineVar=>2,System.Reflection.Emit.OperandType.InlineI8 or System.Reflection.Emit.OperandType.InlineR=>8,System.Reflection.Emit.OperandType.InlineSwitch=>4+4*BitConverter.ToInt32(data,pos),_=>4};
        if(size==4) {int token=BitConverter.ToInt32(data,pos);try{operand=code.OperandType==System.Reflection.Emit.OperandType.InlineString?method.Module.ResolveString(token):code.OperandType is System.Reflection.Emit.OperandType.InlineMethod or System.Reflection.Emit.OperandType.InlineField or System.Reflection.Emit.OperandType.InlineType or System.Reflection.Emit.OperandType.InlineTok?method.Module.ResolveMember(token):token;}catch{operand=token;}}
        else if(size==1)operand=data[pos];else if(size==2)operand=BitConverter.ToUInt16(data,pos);pos+=size;Console.WriteLine($"{offset:X4} {code.Name} {operand}");
    }return;
}
if (args[0]=="types") {
    foreach(var a in assemblies) foreach(var t in (args.Skip(1).All(s=>s.StartsWith('='))?args.Skip(1).Select(s=>a.GetType(s[1..])).Where(t=>t!=null).Cast<Type>():a.GetTypes().Where(t=>args.Skip(1).Any(s=>t.FullName?.Contains(s)==true)))) {
        Console.WriteLine("TYPE " + t.FullName + " BASE " + t.BaseType?.FullName);
        foreach(var m in t.GetMembers(BindingFlags.Public|BindingFlags.NonPublic|BindingFlags.Instance|BindingFlags.Static|BindingFlags.DeclaredOnly)) {
            Console.WriteLine(m.MemberType+" "+m);
            if(m is MethodBase mb) foreach(var p in mb.GetParameters()) Console.WriteLine(" PARAM "+p.Name+" default="+p.DefaultValue);
        }
    } return;
}
if(args[0]=="languagecodes") {
    var rows=(IEnumerable)Call(T("ME3TweaksCore.Objects.GameLanguage").GetMethod("GetLanguagesForGame")!,null,Enum.Parse(T("LegendaryExplorerCore.Packages.MEGame"),"LE1"));
    Save(args[1],rows.Cast<dynamic>().Select(l=>new{code=(string)l.FileCode}).ToArray());return;
}
if(args[0] is "archivelist" or "archiveextract") {
    var seven=AssemblyLoadContext.Default.LoadFromAssemblyPath(Path.Combine(libraries,"SevenZipSharp.dll"));seven.GetType("SevenZip.SevenZipBase")!.GetMethod("SetLibraryPath")!.Invoke(null,new object[]{Path.Combine(libraries,"7z64.dll")});
    using var extractor=(IDisposable)Activator.CreateInstance(seven.GetType("SevenZip.SevenZipExtractor")!,new object[]{Path.GetFullPath(args[1])})!;
    var rows=((IEnumerable)extractor.GetType().GetProperty("ArchiveFileData")!.GetValue(extractor)!).Cast<dynamic>().Select(e=>new{index=(int)e.Index,name=(string)e.FileName,size=(ulong)e.Size,directory=(bool)e.IsDirectory}).ToArray();
    if(args[0]=="archivelist"){Save(args[2],rows);Console.WriteLine("ARCHIVE_ENTRIES "+rows.Length);return;}
    string output=Path.GetFullPath(args[2]);if(!output.StartsWith(Path.Combine(root,"work")+Path.DirectorySeparatorChar,StringComparison.OrdinalIgnoreCase))throw new Exception("Local extraction only");
    var selected=JsonSerializer.Deserialize<string[]>(File.ReadAllText(args[3]))!.ToHashSet();var targets=rows.Where(r=>selected.Contains(r.name)&&!r.directory).ToArray();if(targets.Length!=selected.Count)throw new Exception("Selection missing from archive");
    foreach(var entry in targets){string path=Path.GetFullPath(Path.Combine(output,entry.name.Replace('/',Path.DirectorySeparatorChar)));if(!path.StartsWith(output+Path.DirectorySeparatorChar,StringComparison.OrdinalIgnoreCase)||File.Exists(path))throw new Exception("Unsafe or existing extraction output");}
    Directory.CreateDirectory(output);var method=extractor.GetType().GetMethods().Single(m=>m.Name=="ExtractFiles"&&m.GetParameters().Length==2&&m.GetParameters()[1].ParameterType==typeof(int[]));method.Invoke(extractor,new object[]{output,targets.Select(t=>t.index).ToArray()});Console.WriteLine("EXTRACTED_SELECTED "+targets.Length);return;
}
var games = Array.CreateInstance(T("LegendaryExplorerCore.Packages.MEGame"), 3);
for(int i=0;i<3;i++)games.SetValue(Enum.Parse(games.GetType().GetElementType()!, "LE"+(i+1)),i);
T("LegendaryExplorerCore.LegendaryExplorerCoreLib").GetMethod("InitLib")!.Invoke(null,new object?[]{TaskScheduler.Default,(Action<string>)Console.Error.WriteLine,null,games,false});
T("LegendaryExplorerCore.Compression.OodleHelper").GetMethod("LoadOodleDll")!.Invoke(null,new object[]{Path.Combine(libraries,"oo2core_8_win64.dll")});
if(args[0]=="basefiles") {
    var game=Enum.Parse(T("LegendaryExplorerCore.Packages.MEGame"),args[1]);foreach(string method in new[]{"BaseFileNames","PackagesWithTopLevelClasses"})foreach(string file in (IEnumerable<string>)T("LegendaryExplorerCore.UnrealScript.FileLib").GetMethod(method)!.Invoke(null,new[]{game})!)Console.WriteLine(file);return;
}
if(args[0] is "modcheck" or "optioncheck" or "repaintedoptions" or "wacoptions" or "tablemerge" or "languagecheck" or "applyprobe" or "archivecheck" or "packprobe" or "packitemcheck" or "packlive" or "packaudio" or "packplayer") {
    var logging=AssemblyLoadContext.Default.LoadFromAssemblyPath(Path.Combine(libraries,"Serilog.dll"));var sinkType=logging.GetType("Serilog.Core.ILogEventSink")!;var eventType=logging.GetType("Serilog.Events.LogEvent")!;
    var ab=System.Reflection.Emit.AssemblyBuilder.DefineDynamicAssembly(new AssemblyName("InspectorLogging"),System.Reflection.Emit.AssemblyBuilderAccess.Run);var tb=ab.DefineDynamicModule("Main").DefineType("Sink",TypeAttributes.Public);tb.AddInterfaceImplementation(sinkType);
    var emit=tb.DefineMethod("Emit",MethodAttributes.Public|MethodAttributes.Virtual,typeof(void),new[]{eventType});var il=emit.GetILGenerator();il.Emit(System.Reflection.Emit.OpCodes.Ldarg_1);il.Emit(System.Reflection.Emit.OpCodes.Ldnull);il.Emit(System.Reflection.Emit.OpCodes.Callvirt,eventType.GetMethod("RenderMessage",new[]{typeof(IFormatProvider)})!);il.Emit(System.Reflection.Emit.OpCodes.Call,typeof(Console).GetMethod("WriteLine",new[]{typeof(string)})!);il.Emit(System.Reflection.Emit.OpCodes.Ret);tb.DefineMethodOverride(emit,sinkType.GetMethod("Emit")!);
    var sink=Activator.CreateInstance(tb.CreateType()!);var lc=Activator.CreateInstance(logging.GetType("Serilog.LoggerConfiguration")!)!;var wt=lc.GetType().GetProperty("WriteTo")!.GetValue(lc)!;var sm=wt.GetType().GetMethods().First(m=>m.Name=="Sink"&&!m.IsGenericMethod&&m.GetParameters()[0].ParameterType==sinkType);var sp=sm.GetParameters();var sv=new object?[sp.Length];sv[0]=sink;for(int i=1;i<sv.Length;i++)sv[i]=sp[i].HasDefaultValue?sp[i].DefaultValue:sp[i].ParameterType.IsEnum?Enum.ToObject(sp[i].ParameterType,0):null;sm.Invoke(wt,sv);logging.GetType("Serilog.Log")!.GetProperty("Logger")!.SetValue(null,lc.GetType().GetMethod("CreateLogger")!.Invoke(lc,null));
    var dataDir=Path.Combine(root,"work/tool-state");Directory.CreateDirectory(dataDir);Func<bool,string> dataPath=create=>dataDir;
    var field=T("ME3TweaksCore.Helpers.MCoreFilesystem").GetField("GetAppDataFolder")!;field.SetValue(null,Delegate.CreateDelegate(field.FieldType,dataPath.Target,dataPath.Method));
    var managerBuild=System.Diagnostics.FileVersionInfo.GetVersionInfo(Path.Combine(libraries,"ME3TweaksModManager.dll")).FilePrivatePart;
    T("ME3TweaksModManager.App").GetField("BuildNumber",BindingFlags.Static|BindingFlags.Public|BindingFlags.NonPublic)!.SetValue(null,managerBuild>0?managerBuild:137);
    var le1=Enum.Parse(T("LegendaryExplorerCore.Packages.MEGame"),"LE1");
    if(args[0] is "packprobe" or "packitemcheck" or "packlive" or "packaudio" or "packplayer") {
        var source=Path.GetFullPath(args[1]);var output=Path.GetFullPath(args[2]);var temporary=Path.Combine(root,"work/probe-archive.7z");
        var names=args[0]=="packplayer"?new[]{"moddesc.ini","MergeMods/PlayerWeaponAudio.m3m","DLC_MOD_WAR_ItemRouteCheck/AutoLoad.ini","DLC_MOD_WAR_ItemRouteCheck/CookedPCConsole/WAR_PlayerRouting.pcc","DLC_MOD_WAR_ItemRouteCheck/CookedPCConsole/WAR_PlayerAudio.pcc","README.md","VALIDATION.md","MAPPING.json"}:args[0]=="packaudio"?new[]{"moddesc.ini","MergeMods/ItemRouteCheck.m3m","MergeMods/LiveRouteCheck.m3m","DLC_MOD_WAR_ItemRouteCheck/AutoLoad.ini","DLC_MOD_WAR_ItemRouteCheck/CookedPCConsole/WAR_AudioRouting.pcc","DLC_MOD_WAR_ItemRouteCheck/CookedPCConsole/WAR_ModelAudio.pcc","README.md","VALIDATION.md"}:args[0]=="packlive"?new[]{"moddesc.ini","MergeMods/LiveRouteCheck.m3m","README.md","VALIDATION.md","BASELINE.json"}:args[0]=="packprobe"?new[]{"moddesc.ini","MergeMods/AudioRoutingProbe.m3m","README.md","VALIDATION.md","BASELINE.json"}:new[]{"moddesc.ini","MergeMods/ItemRouteCheck.m3m","DLC_MOD_WAR_ItemRouteCheck/AutoLoad.ini","DLC_MOD_WAR_ItemRouteCheck/CookedPCConsole/WAR_AudioRouting.pcc","README.md","VALIDATION.md"};
        if(args[0]=="packplayer"&&args.Length>4&&args[4]=="full-compat")names=new[]{"moddesc.ini","MergeMods/PlayerWeaponAudio.m3m","DLC_MOD_WAR_ItemRouteCheck/AutoLoad.ini","DLC_MOD_WAR_ItemRouteCheck/CookedPCConsole/WAR_PlayerAudio.pcc","DLC_MOD_WAR_ItemRouteCheck/CookedPCConsole/WAR_PlayerRouting.pcc","DLC_MOD_WAR_ItemRouteCheck/CookedPCConsole/WAR_PlayerRoutingStock.pcc","DLC_MOD_WAR_ItemRouteCheck/CookedPCConsole/WAR_GlobalTlk.pcc"};
        if(args[0]=="packplayer"&&args.Length>4&&args[4]=="unified-full")names=new[]{"moddesc.ini","MergeMods/PlayerWeaponAudio.m3m","DLC_MOD_WAR_ItemRouteCheck/AutoLoad.ini","DLC_MOD_WAR_ItemRouteCheck/CookedPCConsole/WAR_PlayerAudio.pcc","DLC_MOD_WAR_ItemRouteCheck/CookedPCConsole/WAR_PlayerRoutingStock.pcc","Options/SWL/AutoLoad.ini","Options/SWL/CookedPCConsole/WAR_PlayerRouting.pcc"}.Concat(new[]{"","_ES","_DE","_RA","_FR","_IT","_PLPC","_JA","_GE","_RU","_FE","_IE","_PL"}.Select(s=>"DLC_MOD_WAR_ItemRouteCheck/CookedPCConsole/WAR_GlobalTlk"+s+".pcc")).ToArray();
        if(args[0]=="packplayer"&&args.Length>4&&args[4]=="unified-12")names=new[]{"moddesc.ini","MergeMods/PlayerWeaponAudio.m3m","DLC_MOD_WAR/AutoLoad.ini","DLC_MOD_WAR/CookedPCConsole/WAR_PlayerAudio.pcc","DLC_MOD_WAR/CookedPCConsole/WAR_PlayerRoutingStock.pcc","Options/SWL/AutoLoad.ini","Options/SWL/CookedPCConsole/WAR_PlayerRouting.pcc"}.Concat(new[]{"","_ES","_DE","_RA","_FR","_IT","_PLPC","_JA","_GE","_RU","_FE","_IE","_PL"}.Select(s=>"DLC_MOD_WAR/CookedPCConsole/WAR_GlobalTlk"+s+".pcc")).ToArray();
        var files=names.ToDictionary(n=>n.Replace('/',Path.DirectorySeparatorChar),n=>Path.Combine(source,n));
        if(files.Values.Any(f=>!File.Exists(f)))throw new Exception("Incomplete package");
        foreach(var file in files.Values)File.SetLastWriteTimeUtc(file,new DateTime(2026,11,5,0,0,0,DateTimeKind.Utc));
        var folders=new Dictionary<string,string>();foreach(var name in names){var parent=Path.GetDirectoryName(name.Replace('/',Path.DirectorySeparatorChar));while(!string.IsNullOrEmpty(parent)){folders[parent]=null!;Directory.SetLastWriteTimeUtc(Path.Combine(source,parent),new DateTime(2026,11,5,0,0,0,DateTimeKind.Utc));parent=Path.GetDirectoryName(parent);}}
        var seven=AssemblyLoadContext.Default.LoadFromAssemblyPath(Path.Combine(libraries,"SevenZipSharp.dll"));seven.GetType("SevenZip.SevenZipBase")!.GetMethod("SetLibraryPath")!.Invoke(null,new object[]{Path.Combine(libraries,"7z64.dll")});
        var ct=seven.GetType("SevenZip.SevenZipCompressor")!;var compressor=Activator.CreateInstance(ct)!;
        ct.GetProperty("CompressionMode")!.SetValue(compressor,Enum.Parse(seven.GetType("SevenZip.CompressionMode")!,"Create"));
        ct.GetProperty("CompressionLevel")!.SetValue(compressor,Enum.Parse(seven.GetType("SevenZip.CompressionLevel")!,"None"));
        var cp=(IDictionary)ct.GetProperty("CustomParameters")!.GetValue(compressor)!;cp["s"]="off";
        var compress=ct.GetMethods().First(m=>m.Name=="CompressFileDictionary"&&m.GetParameters()[0].ParameterType.IsAssignableFrom(typeof(Dictionary<string,string>)));
        Call(compress,compressor,folders,temporary);
        ct.GetProperty("CompressionMode")!.SetValue(compressor,Enum.Parse(seven.GetType("SevenZip.CompressionMode")!,"Append"));Call(compress,compressor,files,temporary);
        Directory.CreateDirectory(Path.GetDirectoryName(output)!);
        if(File.Exists(output)){if(!File.ReadAllBytes(output).SequenceEqual(File.ReadAllBytes(temporary)))throw new Exception("Existing release differs; preserve it and change the output version/name");}else File.Copy(temporary,output);
        Save(args[3],new{archive=output,bytes=new FileInfo(output).Length,sha256=Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(File.ReadAllBytes(output))),files=names});Console.WriteLine("PACKAGED_7Z");return;
    }
    if(args[0]=="archivecheck") {
        var seven=AssemblyLoadContext.Default.LoadFromAssemblyPath(Path.Combine(libraries,"SevenZipSharp.dll"));seven.GetType("SevenZip.SevenZipBase")!.GetMethod("SetLibraryPath")!.Invoke(null,new object[]{Path.Combine(libraries,"7z64.dll")});
        var found=new List<object>();var failed=new List<object>();Delegate Callback(List<object> list){var p=System.Linq.Expressions.Expression.Parameter(T("ME3TweaksModManager.modmanager.objects.mod.Mod"));return System.Linq.Expressions.Expression.Lambda(typeof(Action<>).MakeGenericType(p.Type),System.Linq.Expressions.Expression.Call(System.Linq.Expressions.Expression.Constant(list),typeof(List<object>).GetMethod("Add")!,System.Linq.Expressions.Expression.Convert(p,typeof(object))),p).Compile();}
        Call(T("ME3TweaksModManager.modmanager.importer.ModArchiveInspector").GetMethod("FindModsInArchive",BindingFlags.Static|BindingFlags.Public|BindingFlags.NonPublic)!,null,Path.GetFullPath(args[1]),Callback(found),Callback(failed));
        var archiveValid=found.All(m=>(bool)m.GetType().GetProperty("ValidMod")!.GetValue(m)!);Save(args[2],new{found=found.Count,failed=failed.Count,valid=archiveValid,reasons=failed.Select(m=>m.GetType().GetProperty("LoadFailedReason")!.GetValue(m)?.ToString()).ToArray()});if(found.Count!=1||failed.Count!=0||!archiveValid)throw new Exception("Archive import validation failed");Console.WriteLine("ARCHIVE_IMPORT_OK");return;
    }
    if(args[0]=="tablemerge") {
        string targetPath=Path.GetFullPath(args[1]);
        if(!targetPath.StartsWith(Path.Combine(root,"work")+Path.DirectorySeparatorChar,StringComparison.OrdinalIgnoreCase))
            throw new Exception("Local fixture required");
        var targetType=T("ME3TweaksCore.Targets.GameTarget");
        var gameTarget=Activator.CreateInstance(targetType,new object[]{le1,targetPath,false,false,true,true})!;
        var enginePath=Path.Combine(targetPath,"BioGame","CookedPCConsole","Engine.pcc");
        var packageType=T("LegendaryExplorerCore.Packages.MEPackageHandler");
        var openEngine=packageType.GetMethods().Single(m=>m.Name=="OpenMEPackage" && m.GetParameters()[0].ParameterType==typeof(string));
        using var engine=(IDisposable)Call(openEngine,null,enginePath);
        var mergeType=T("ME3TweaksCore.ME3Tweaks.M3Merge.Bio2DATable.Bio2DAMerge");
        var merger=mergeType.GetMethod("MergeManifest",BindingFlags.Static|BindingFlags.NonPublic)!;
        var container=Activator.CreateInstance(merger.GetParameters()[4].ParameterType)!;
        Call(container.GetType().GetMethod("InsertTargetPackage")!,container,engine);
        var vanillaNames=((IEnumerable)((dynamic)engine).Exports).Cast<dynamic>()
            .Where(e=>e.ClassName is "Bio2DA" or "Bio2DANumberedRows")
            .Select(e=>(string)e.ObjectName.Name).ToList();
        container.GetType().GetProperty("VanillaTableNames")!.SetValue(container,vanillaNames);
        var callbackType=merger.GetParameters()[3].ParameterType;
        var callbackParams=callbackType.GetMethod("Invoke")!.GetParameters()
            .Select(p=>System.Linq.Expressions.Expression.Parameter(p.ParameterType)).ToArray();
        var record=System.Linq.Expressions.Expression.Lambda(callbackType,System.Linq.Expressions.Expression.Empty(),callbackParams).Compile();
        foreach(string path in args.Skip(2)) {
            string manifestPath=Path.GetFullPath(path);
            if(!manifestPath.StartsWith(targetPath+Path.DirectorySeparatorChar,StringComparison.OrdinalIgnoreCase))
                throw new Exception("Local 2DA manifest required");
            if(!(bool)Call(merger,null,Path.GetDirectoryName(manifestPath)!,manifestPath,gameTarget,record,container))
                throw new Exception("Native 2DA manifest merge failed");
        }
        Call(T("LegendaryExplorerCore.Packages.PackageSaver").GetMethod("Save")!,null,engine,enginePath);
        Console.WriteLine("NATIVE_2DA_MERGE_OK");return;
    }
    var model=Activator.CreateInstance(T("ME3TweaksModManager.modmanager.objects.mod.Mod"),new object[]{Path.GetFullPath(args[1]),le1,false})!;
    bool valid=(bool)model.GetType().GetProperty("ValidMod")!.GetValue(model)!;if(!valid)throw new Exception("Native mod descriptor parser rejected package");
    if(args[0]=="modcheck") {var old=(IEnumerable?)model.GetType().GetField("OutdatedCustomDLC",BindingFlags.Instance|BindingFlags.Public|BindingFlags.NonPublic)?.GetValue(model);Save(args[2],new{valid,descriptor=Path.GetFullPath(args[1]),outdatedDlc=old?.Cast<object>().Select(x=>x.ToString()).ToArray()});Console.WriteLine("MOD_VALID");return;}
    if(args[0]=="languagecheck") {
        // The normal constructor only initializes UI theme resources. A data
        // carrier avoids requiring a WPF window for this read-only validator.
        var item=System.Runtime.CompilerServices.RuntimeHelpers.GetUninitializedObject(T("ME3TweaksModManager.modmanager.objects.deployment.checks.DeploymentChecklistItem"));
        var baseState=Activator.CreateInstance(item.GetType().BaseType!)!;
        for(Type? b=item.GetType().BaseType;b!=null;b=b.BaseType)foreach(var f in b.GetFields(BindingFlags.Instance|BindingFlags.Public|BindingFlags.NonPublic|BindingFlags.DeclaredOnly))f.SetValue(item,f.GetValue(baseState));
        item.GetType().GetField("ModToValidateAgainst")!.SetValue(item,model);
        Call(T("ME3TweaksModManager.modmanager.objects.deployment.checks.LanguageChecks").GetMethod("CheckLocalizations",BindingFlags.Static|BindingFlags.Public|BindingFlags.NonPublic)!,null,item);
        bool messages=(bool)Call(item.GetType().GetMethod("HasAnyMessages")!,item);
        Save(args[2],new{passed=!messages,hasMessages=messages,headlessUiCarrier=true,officialDeployment=false,itemText=item.GetType().GetProperty("ItemText")!.GetValue(item)?.ToString(),toolTip=item.GetType().GetProperty("ToolTip")!.GetValue(item)?.ToString()});
        if(messages)throw new Exception("Native deployment language check reported issues");Console.WriteLine("NATIVE_LANGUAGE_CHECK_OK");return;
    }
    if(args[0] is "repaintedoptions" or "wacoptions") {
        var metadataType=T("ME3TweaksCore.GameFilesystem.MetaCMM");
        var dictionaryType=T("LegendaryExplorerCore.Misc.CaseInsensitiveDictionary`1").MakeGenericType(metadataType);
        var reports=new List<object>();
        bool wacCheck=args[0]=="wacoptions";
        bool supportsV2=!wacCheck && args.Length>3;
        foreach(bool wac in wacCheck?new[]{false,true}:new[]{false})
        foreach(bool mako in wacCheck?new[]{false,true}:new[]{false})
        foreach(int awrVersion in supportsV2?new[]{0,1,2}:new[]{0,1}) foreach(int swl in new[]{0,1,2})
        foreach(bool frontier in args.Length>4 && awrVersion==2?new[]{false,true}:new[]{false}) {
            bool repainted=awrVersion!=0;
            object? testTarget=null;
            if(supportsV2 || wacCheck) {
                string caseName=wacCheck ? $"WAC{wac}-Mako{mako}-Legacy{repainted}-SWL{swl}" : $"AWR{awrVersion}-SWL{swl}-Frontier{frontier}";
                string optionFixture=Path.Combine(Path.GetDirectoryName(Path.GetFullPath(args[2]))!,"option-fixtures",caseName);
                if(!optionFixture.StartsWith(Path.Combine(root,"work")+Path.DirectorySeparatorChar,StringComparison.OrdinalIgnoreCase))
                    throw new Exception("Local fixture required");
                Directory.CreateDirectory(optionFixture);
                if(awrVersion==2) {
                    string cooked=Path.Combine(optionFixture,"BioGame","DLC","DLC_MOD_AWR","CookedPCConsole");
                    Directory.CreateDirectory(cooked);
                    foreach(string file in new[]{"DLC_MOD_AWR_2DA.pcc","DLC_MOD_AWR-2DAMerge.m3da"})
                        File.Copy(Path.Combine(args[3],"CookedPCConsole",file),Path.Combine(cooked,file),true);
                }
                var wpf=AssemblyLoadContext.Default.LoadFromAssemblyPath(Path.Combine(libraries,"ME3TweaksCoreWPF.dll"));
                testTarget=Activator.CreateInstance(wpf.GetType("ME3TweaksCoreWPF.Targets.GameTargetWPF")!,new object[]{le1,optionFixture,false,false,true,true})!;
            }
            var mapped=Activator.CreateInstance(dictionaryType)!;
            void Record(string folder, params string[] keys) {
                var meta=Activator.CreateInstance(metadataType)!;
                metadataType.GetProperty("OptionKeysSelectedAtInstallTime")!.SetValue(meta,keys.ToList());
                dictionaryType.GetMethod("Add",new[]{typeof(string),metadataType})!.Invoke(mapped,new[]{(object)folder,meta});
            }
            Record("DLC_MOD_AdvancedWeaponModels");
            if(repainted) Record("DLC_MOD_AWR");
            if(frontier || (wacCheck && repainted)) Record("DLC_MOD_FrontierMarine");
            if(wac) Record("DLC_MOD_WAC");
            if(mako) Record("DLC_MOD_MakoUpgrades");
            if(swl!=0) Record("DLC_MOD_WeaponLoadouts",swl==2?new[]{"591EBBF9"}:Array.Empty<string>());
            var fresh=Activator.CreateInstance(model.GetType(),new object[]{Path.GetFullPath(args[1]),le1,false})!;
            var optionType=T("ME3TweaksModManager.modmanager.objects.alternates.AlternateOption");
            var alternates=(IList)Activator.CreateInstance(typeof(List<>).MakeGenericType(optionType))!;
            foreach(dynamic alt in (IEnumerable)Call(fresh.GetType().GetMethod("GetAllAlternates")!,fresh)) {
                alternates.Add(alt);
                Call(((object)alt).GetType().GetMethod("SetupInitialSelection")!,alt,testTarget,fresh,mapped);
            }
            var hasLegacyMakoPatch=wacCheck && alternates.Cast<dynamic>().Any(alt=>(string)alt.OptionKey=="MakoDetected");
            var update=optionType.GetMethod("UpdateSelectability",BindingFlags.Instance|BindingFlags.NonPublic)!;
            foreach(object alt in alternates) Call(update,alt,alternates,fresh,testTarget);
            var selected=alternates.Cast<dynamic>().Where(alt=>(bool)alt.UIIsSelected).Select(alt=>(string)alt.OptionKey).ToArray();
            var expected=new List<string>();
            if(wacCheck) {
                if(wac) {
                    expected.AddRange(new[]{"WACAudio","WACRoute"});
                    if(swl==2) expected.AddRange(new[]{"WACSWLAudio","WACSWLVisual"});
                } else if(swl!=0) expected.Add("SWLCompatibility");
                if(mako && hasLegacyMakoPatch) expected.AddRange(new[]{"MakoDetected","MakoFireOn"});
            } else if(repainted) {
                expected.Add("RepaintedAudio");
                if(awrVersion==2) expected.Add("Repainted2");
                if(frontier) expected.Add("FrontierDetected");
                if(swl==2) {
                    expected.Add("RepaintedSWLAudio");
                    if(frontier) expected.AddRange(new[]{"FrontierSWLVisual","FrontierSWLSlot"});
                    else if(awrVersion==2) expected.AddRange(new[]{"Repainted2SWLVisual","Repainted2SWLSlot"});
                    else expected.Add("RepaintedSWLVisual");
                }
            } else if(swl!=0) expected.Add("SWLCompatibility");
            if(!expected.ToHashSet().SetEquals(selected)) throw new Exception($"Incorrect alternates for Repainted={repainted}, SWL={swl}: {string.Join(", ",selected)}");
            var paths=new List<string>();
            if(supportsV2 || wacCheck) {
                var optionsType=T("ME3TweaksModManager.modmanager.objects.installer.ModInstallOptionsPackage");
                var install=Activator.CreateInstance(optionsType)!;
                optionsType.GetProperty("ModBeingInstalled")!.SetValue(install,fresh);
                optionsType.GetProperty("InstallTarget")!.SetValue(install,testTarget);
                var selectionProperty=optionsType.GetProperty("SelectedOptions")!;
                var selections=(IDictionary)Activator.CreateInstance(selectionProperty.PropertyType)!;
                foreach(dynamic job in (IEnumerable)fresh.GetType().GetField("InstallationJobs")!.GetValue(fresh)!) {
                    var choices=(IList)Activator.CreateInstance(selectionProperty.PropertyType.GenericTypeArguments[1])!;
                    foreach(dynamic alt in job.GetAllAlternates()) if(alt.UIIsSelected) choices.Add(alt);
                    selections.Add(job.Header,choices);
                }
                selectionProperty.SetValue(install,selections);
                object PropOf(object o,string name)=>o.GetType().GetProperty(name,BindingFlags.Instance|BindingFlags.Public|BindingFlags.NonPublic)!.GetValue(o)!;
                var queues=Call(fresh.GetType().GetMethod("GetInstallationQueues")!,fresh,install);
                foreach(object job in (IEnumerable)PropOf(queues,"UnpackedJobMappings")) {
                    if(PropOf(PropOf(job,"Key"),"Header").ToString()!="CUSTOMDLC") continue;
                    foreach(object file in (IEnumerable)PropOf(PropOf(job,"Value"),"FileMapping"))
                        paths.Add((string)PropOf(PropOf(file,"Value"),"FilePath"));
                }
            }
            if(wacCheck) {
                bool joint=wac && swl==2;
                var expectedSources=new Dictionary<string,string>{
                    ["AutoLoad.ini"]=joint?"Options/WACSWL":wac?"Options/WAC":swl!=0?"Options/SWL":"DLC_MOD_WAR",
                    ["WAR_PlayerRoutingStock.pcc"]=wac?"Options/WAC":"DLC_MOD_WAR"
                };
                if(joint || (!wac && swl!=0)) expectedSources["WAR_PlayerRouting.pcc"]=joint?"Options/WACSWL":"Options/SWL";
                if(wac) expectedSources["WAR_WACTyphoon.pcc"]="Options/WAC";
                if(joint) {
                    expectedSources["WAR_WACSWL_2DA.pcc"]="Options/WACSWL";
                    expectedSources["DLC_MOD_WAR-WACSWL-2DAMerge.m3da"]="Options/WACSWL";
                }
                foreach(var entry in expectedSources) {
                    var sources=paths.Where(p=>Path.GetFileName(p)==entry.Key).Select(p=>p.Replace('\\','/')).ToArray();
                    if(sources.Length!=1 || !sources[0].Contains(entry.Value+"/",StringComparison.OrdinalIgnoreCase))
                        throw new Exception($"Incorrect {entry.Key} for WAC={wac}, Mako={mako}, SWL={swl}: {string.Join(", ",sources)}");
                }
                foreach(string file in new[]{"WAR_PlayerRouting.pcc","WAR_WACTyphoon.pcc","WAR_WACSWL_2DA.pcc","DLC_MOD_WAR-WACSWL-2DAMerge.m3da"})
                    if(paths.Any(p=>Path.GetFileName(p)==file)!=expectedSources.ContainsKey(file))
                        throw new Exception($"Unexpected {file} for WAC={wac}, Mako={mako}, SWL={swl}");
            } else if(supportsV2) {
                bool slot=awrVersion==2 && swl==2;
                foreach(string file in new[]{"DLC_MOD_WAR-Repainted2SWL-2DAMerge.m3da","WAR_Repainted2SWL_2DA.pcc"})
                    if(paths.Any(p=>Path.GetFileName(p)==file)!=slot)
                        throw new Exception($"Unexpected {file} selection for AWR {awrVersion}, SWL {swl}");
                if(slot) {
                    string expectedSlot=Path.Combine("Options",frontier?"FrontierSWL":"Repainted2SWL","CookedPCConsole","WAR_Repainted2SWL_2DA.pcc");
                    if(!paths.Any(p=>p.EndsWith(expectedSlot,StringComparison.OrdinalIgnoreCase)))
                        throw new Exception($"Expected table payload {expectedSlot}");
                }
                string routeFolder=awrVersion!=0 ? "Repainted" : "SWL";
                bool selectedSWL=awrVersion==0 ? swl!=0 : swl==2;
                if(awrVersion!=0 && selectedSWL) routeFolder="RepaintedSWL";
                string routeFile=selectedSWL?"WAR_PlayerRouting.pcc":"WAR_PlayerRoutingStock.pcc";
                string routePath=(awrVersion!=0 || selectedSWL)
                    ? Path.Combine("Options",routeFolder,"CookedPCConsole",routeFile)
                    : Path.Combine("DLC_MOD_WAR","CookedPCConsole",routeFile);
                if(!paths.Any(p=>p.EndsWith(routePath,StringComparison.OrdinalIgnoreCase)))
                    throw new Exception($"Expected routing path {routePath}");
            }
            if(wacCheck) reports.Add(new{wac,mako,legacy=repainted,swl,selected,paths});
            else reports.Add(new{repainted,awrVersion,swl,frontier,selected,paths});
        }
        Save(args[2],reports);Console.WriteLine(wacCheck?"WAC_OPTIONS_OK":"REPAINTED_OPTIONS_OK");return;
    }
    if(args[0]=="optioncheck") {
        var reports=new List<object>();
        var alternates=((IEnumerable)Call(model.GetType().GetMethod("GetAllAlternates")!,model)).Cast<object>().ToArray();
        if(alternates.Length!=1)throw new Exception("Expected one visible SWL compatibility option");
        foreach(bool installed in new[]{false,true}){
            var mapped=Activator.CreateInstance(T("LegendaryExplorerCore.Misc.CaseInsensitiveDictionary`1").MakeGenericType(T("ME3TweaksCore.GameFilesystem.MetaCMM")))!;
            if(installed)mapped.GetType().GetMethod("Add",new[]{typeof(string),T("ME3TweaksCore.GameFilesystem.MetaCMM")})!.Invoke(mapped,new[]{(object)"DLC_MOD_WeaponLoadouts",Activator.CreateInstance(T("ME3TweaksCore.GameFilesystem.MetaCMM"))!});
            foreach(dynamic alternate in alternates){
                Call(((object)alternate).GetType().GetMethod("SetupInitialSelection")!,alternate,null,model,mapped);
                bool selected=alternate.UIIsSelected;
                if(selected!=installed)throw new Exception("SWL auto-selection mismatch");
                object? queues=null;
                if(args.Length>3){
                    string queueFixture=Path.GetFullPath(args[3]);if(!queueFixture.StartsWith(Path.Combine(root,"work")+Path.DirectorySeparatorChar,StringComparison.OrdinalIgnoreCase))throw new Exception("Local queue fixture required");
                    dynamic installOptions=Activator.CreateInstance(T("ME3TweaksModManager.modmanager.objects.installer.ModInstallOptionsPackage"))!;
                    ((object)installOptions).GetType().GetProperty("ModBeingInstalled")!.SetValue(installOptions,model);
                    ((object)installOptions).GetType().GetProperty("InstallTarget")!.SetValue(installOptions,Activator.CreateInstance(T("ME3TweaksCore.Targets.GameTarget"),new object[]{le1,queueFixture,false,false,false,true})!);
                    var selectionType=((object)installOptions).GetType().GetProperty("SelectedOptions")!.PropertyType;
                    var selections=(IDictionary)Activator.CreateInstance(selectionType)!;
                    foreach(dynamic job in (IEnumerable)model.GetType().GetField("InstallationJobs")!.GetValue(model)!){
                        var chosen=(IList)Activator.CreateInstance(selectionType.GenericTypeArguments[1])!;
                        if(selected&&job.Header.ToString()=="CUSTOMDLC")chosen.Add(alternate);
                        selections.Add(job.Header,chosen);
                    }
                    ((object)installOptions).GetType().GetProperty("SelectedOptions")!.SetValue(installOptions,selections);
                    object mapping=Call(model.GetType().GetMethod("GetInstallationQueues")!,model,(object)installOptions);
                    var files=new List<object>();
                    object GetProp(object o,string name)=>o.GetType().GetProperty(name,BindingFlags.Instance|BindingFlags.Public|BindingFlags.NonPublic)!.GetValue(o)!;
                    foreach(object job in (IEnumerable)GetProp(mapping,"UnpackedJobMappings"))foreach(object kv in (IEnumerable)GetProp(GetProp(job,"Value"),"FileMapping")){
                        object sourceFile=GetProp(kv,"Value");
                        files.Add(new{job=GetProp(GetProp(job,"Key"),"Header").ToString(),destination=(string)GetProp(kv,"Key"),source=(string)GetProp(sourceFile,"FilePath"),alternate=(bool)GetProp(sourceFile,"AltApplied")});
                    }
                    queues=files;
                }
                reports.Add(new{swlInstalled=installed,selected,condition=alternate.Condition.ToString(),operation=alternate.Operation.ToString(),source=(string)alternate.AlternateDLCFolder,destination=(string)alternate.DestinationDLCFolder,queues});
            }
        }
        Save(args[2],new{valid,cases=reports,gameWrites=false});Console.WriteLine("OPTION_SELECTION_OK");return;
    }
    var fixture=Path.GetFullPath(args[2]);if(!fixture.StartsWith(Path.Combine(root,"work")+Path.DirectorySeparatorChar,StringComparison.OrdinalIgnoreCase))throw new Exception("Target must be a project-local fixture");
    var target=Activator.CreateInstance(T("ME3TweaksCore.Targets.GameTarget"),new object[]{le1,fixture,false,false,false,true})!;
    var mmp=Activator.CreateInstance(T("ME3TweaksModManager.modmanager.objects.mod.merge.MergeModPackage"))!;
    void Set(object obj,string name,object value){var f=obj.GetType().GetField(name,BindingFlags.Instance|BindingFlags.Public|BindingFlags.NonPublic);if(f!=null)f.SetValue(obj,value);else obj.GetType().GetProperty(name)!.SetValue(obj,value);}
    Set(mmp,"Target",target);Set(mmp,"AssociatedMod",model);Set(mmp,"OpenedBasegameCache",Activator.CreateInstance(T("LegendaryExplorerCore.Packages.PackageCache"),new object?[]{"LE1 merge fixture"})!);
    foreach(dynamic kv in (IEnumerable)mmp.GetType().GetProperty("LoadedFiles")!.GetValue(mmp)!)if(!((string)kv.Value).StartsWith(fixture+Path.DirectorySeparatorChar,StringComparison.OrdinalIgnoreCase))throw new Exception("Unsafe fixture resolution");
    using var stream=File.OpenRead(args[3]);dynamic mm=Call(T("ME3TweaksModManager.modmanager.objects.mod.merge.MergeModLoader").GetMethod("LoadMergeMod")!,null,stream,Path.GetFileName(args[3]),true,true);
    bool applied=(bool)mm.ApplyMergeMod((dynamic)mmp,(Action<int>)(n=>{}));if(!applied)throw new Exception("Native merge application failed");Console.WriteLine("MERGE_APPLIED_OK");return;
}
if(args[0]=="coalesced") {
    using var stream=File.OpenRead(args[1]);var files=(IEnumerable)T("LegendaryExplorerCore.Coalesced.CoalescedConverter").GetMethod("DecompileLE1LE2ToMemory")!.Invoke(null,new object[]{stream,Path.GetFileName(args[1])})!;
    Directory.CreateDirectory(args[2]);foreach(dynamic kv in files)File.WriteAllText(Path.Combine(args[2],Path.GetFileName((string)kv.Key)),kv.Value.ToString());return;
}
if(args[0]=="merges") {
    var loader=T("ME3TweaksModManager.modmanager.objects.mod.merge.MergeModLoader").GetMethod("LoadMergeMod")!;
    var reports=new List<object>();
    foreach(var file in Directory.GetFiles(args[1],"*.m3m",SearchOption.AllDirectories)) {
        using var stream=File.OpenRead(file); dynamic mm=Call(loader,null,stream,Path.GetFileName(file),true,false);
        var assets=new Dictionary<string,object>(); var folder=Path.Combine(args[2],Path.GetFileNameWithoutExtension(file));Directory.CreateDirectory(folder);
        foreach(dynamic kv in mm.Assets) {object asset=kv.Value;var bytes=(byte[]?)asset.GetType().GetField("AssetBinary")!.GetValue(asset);string key=kv.Key;
            if(bytes==null)continue; var target=Path.GetFullPath(Path.Combine(folder,key));if(!target.StartsWith(Path.GetFullPath(folder)+Path.DirectorySeparatorChar,StringComparison.OrdinalIgnoreCase))throw new Exception("Unsafe asset path");Directory.CreateDirectory(Path.GetDirectoryName(target)!);File.WriteAllBytes(target,bytes);assets[key]=new{bytes=bytes.Length,path=target};
        }
        var json=JsonSerializer.Serialize((object)mm,new JsonSerializerOptions{IncludeFields=true,IgnoreReadOnlyProperties=false,ReferenceHandler=System.Text.Json.Serialization.ReferenceHandler.IgnoreCycles,WriteIndented=true});
        File.WriteAllText(Path.Combine(folder,"merge.json"),json);reports.Add(new{file,assets});
    } Save(Path.Combine(args[2],"index.json"),reports);return;
}
if(args[0]=="decompilemerge") {T("ME3TweaksModManager.modmanager.objects.mod.merge.MergeModLoader").GetMethod("DecompileM3M")!.Invoke(null,new object[]{Path.GetFullPath(args[1]),Path.GetFullPath(args[2])});return;}
if(args[0]=="compilemerge") {Console.WriteLine(T("ME3TweaksModManager.modmanager.objects.mod.merge.MergeModLoader").GetMethod("SerializeManifest")!.Invoke(null,new object[]{Path.GetFullPath(args[1]),2}));return;}
if(args[0]=="newpackage") {
    var output=Path.GetFullPath(args[1]);if(!output.StartsWith(Path.Combine(root,"work")+Path.DirectorySeparatorChar,StringComparison.OrdinalIgnoreCase)||File.Exists(output))throw new Exception("New project-local package required");
    Directory.CreateDirectory(Path.GetDirectoryName(output)!);
    using var created=(IDisposable)Call(T("LegendaryExplorerCore.Packages.MEPackageHandler").GetMethod("CreateAndOpenPackage")!,null,output,Enum.Parse(T("LegendaryExplorerCore.Packages.MEGame"),"LE1"),false);
    Call(T("LegendaryExplorerCore.Packages.PackageSaver").GetMethod("Save")!,null,created,output);Console.WriteLine("LOCAL_PACKAGE_CREATED");return;
}
var open=T("LegendaryExplorerCore.Packages.MEPackageHandler").GetMethods().First(m=>m.Name=="OpenMEPackage"&&m.GetParameters()[0].ParameterType==typeof(string));
if(args[0]=="tlkcheck") {
    using var p=(IDisposable)Call(open,null,Path.GetFullPath(args[1]));dynamic pkc=p;var found=new List<object>();
    foreach(dynamic e in ((IEnumerable)pkc.Exports).Cast<dynamic>().Where(e=>(string)e.ClassName=="BioTlkFile")){
        dynamic tf=Activator.CreateInstance(T("LegendaryExplorerCore.TLK.ME1.ME1TalkFile"),new object[]{(object)e})!;
        string value=(string)Call(tf.GetType().GetMethod("FindDataById"),tf,19871001,false,true,true,true);
        if(value!="LE1 Weapon Audio Restoration - AWM Full")throw new Exception("Localized name missing");found.Add(new{path=(string)e.InstancedFullPath,text=value});
    }Save(args[2],new{passed=found.Count==2,entries=found});return;
}
if(args[0]=="inventory") {
    var rows=new List<object>();foreach(var file in Directory.GetFiles(args[1],args[3],SearchOption.AllDirectories)) {
        using var item=(IDisposable)Call(open,null,file);dynamic ip=item;
        var entries=new List<object>();var firing=new List<object>();var meshOwners=new List<object>();foreach(dynamic ex in ip.Exports) {
            string cls=ex.ClassName;
            if(cls=="SkeletalMeshComponent"&&((string)ex.InstancedFullPath).Contains("Default__"))foreach(dynamic prop in ex.GetProperties()) {
                if(prop.Name.ToString()!="SkeletalMesh")continue;int id=prop.Value;string component=ex.InstancedFullPath;meshOwners.Add(new{weapon=component[..component.LastIndexOf('.')],mesh=(string)ip.GetEntry(id).InstancedFullPath});
            }
            if(cls.StartsWith("SFXWeapon")&&((string)ex.InstancedFullPath).Contains("Default__"))foreach(dynamic prop in ex.GetProperties()) {
                string name=prop.Name.ToString();if(!name.Contains("Sound"))continue;object value=prop;var val=value.GetType().GetProperty("Value")?.GetValue(value);string? resolved=null;if(value.GetType().Name=="ObjectProperty"&&val is int id&&id!=0)resolved=ip.GetEntry(id)?.InstancedFullPath;
                firing.Add(new{weapon=(string)ex.InstancedFullPath,property=name,value=val?.ToString(),resolved});
            }
            if(cls is not ("SkeletalMesh" or "WwiseEvent" or "WwiseStream" or "WwiseBank" or "BioWeaponSoundsSet" or "BioItemWeaponRanged" or "Bio2DA" or "Bio2DANumberedRows"))continue;
            entries.Add(new{path=(string)ex.InstancedFullPath,cls,index=(int)ex.UIndex});
        }rows.Add(new{file,exports=entries,firing,meshOwners});
    } Save(args[2],rows);Console.WriteLine("PACKAGES "+rows.Count);return;
}
if(args[0]=="classscan") {
    var quick=T("LegendaryExplorerCore.Packages.MEPackageHandler").GetMethod("UnsafePartialLoad")!;
    var predType=quick.GetParameters()[1].ParameterType;var predArg=System.Linq.Expressions.Expression.Parameter(T("LegendaryExplorerCore.Packages.ExportEntry"));
    var predicate=System.Linq.Expressions.Expression.Lambda(predType,System.Linq.Expressions.Expression.Constant(false),predArg).Compile();
    var classes=args[3].Split(',').ToHashSet();var rows=new List<object>();int count=0;
    foreach(var file in Directory.GetFiles(args[1],"*.pcc",SearchOption.AllDirectories)) {
        using var item=(IDisposable)quick.Invoke(null,new object[]{file,predicate})!;dynamic ip=item;var entries=new List<object>();foreach(dynamic ex in ip.Exports) {string cls=ex.ClassName;if(!classes.Contains(cls))continue;entries.Add(new{path=(string)ex.InstancedFullPath,cls,index=(int)ex.UIndex});}
        if(entries.Count>0)rows.Add(new{file,exports=entries});if(++count%500==0)Console.WriteLine("SCANNED "+count);
    }Save(args[2],new{packagesScanned=count,matches=rows});Console.WriteLine("SCANNED "+count+" MATCHED "+rows.Count);return;
}
if(args[0]=="meshfingerprints") {
    var rows=new List<object>();var files=Directory.Exists(args[1])?Directory.GetFiles(args[1],args[3],SearchOption.AllDirectories):new[]{args[1]};
    var from=T("LegendaryExplorerCore.Unreal.BinaryConverters.ObjectBinary").GetMethods().Single(m=>m.Name=="From"&&!m.IsGenericMethod);
    foreach(var file in files) {using var item=(IDisposable)Call(open,null,file);dynamic ip=item;foreach(dynamic ex in ip.Exports) {
        if((string)ex.ClassName!="SkeletalMesh")continue;dynamic mesh=Call(from,null,(object)ex);dynamic lod=mesh.LODModels[0];
        var vertices=(IEnumerable)(ip.Game.ToString()=="ME1"?lod.ME1VertexBufferGPUSkin:lod.VertexBufferGPUSkin.VertexData);
        var positions=vertices.Cast<dynamic>().Select(v=>(System.Numerics.Vector3)v.Position).ToArray();
        rows.Add(new{file,path=(string)ex.InstancedFullPath,vertices=positions.Select(v=>new[]{v.X,v.Y,v.Z}).ToArray(),indices=(ushort[])lod.IndexBuffer});
    }}Save(args[2],rows);Console.WriteLine("MESHES "+rows.Count);return;
}
if(args[0]=="isactpair") {
    var pairType=T("LegendaryExplorerCore.Sound.ISACT.ISACTBankPair");var bankType=T("LegendaryExplorerCore.Sound.ISACT.ISACTBank");
    object pair=Activator.CreateInstance(pairType)!;
    using(var icb=File.OpenRead(args[1]))pairType.GetProperty("ICBBank")!.SetValue(pair,Activator.CreateInstance(bankType,new object[]{icb}));
    using(var isb=File.OpenRead(args[2]))pairType.GetProperty("ISBBank")!.SetValue(pair,Activator.CreateInstance(bankType,new object[]{isb}));
    byte[] raw=(byte[])T("LegendaryExplorerCore.Sound.ISACT.ISACTHelper").GetMethod("SerializePairedBanks")!.Invoke(null,new[]{pair})!;
    var output=Path.GetFullPath(args[3]);if(!output.StartsWith(Path.Combine(root,"work")+Path.DirectorySeparatorChar,StringComparison.OrdinalIgnoreCase)||File.Exists(output))throw new Exception("Fresh project-local output required");
    Directory.CreateDirectory(Path.GetDirectoryName(output)!);File.WriteAllBytes(output,raw);
    object roundtrip=T("LegendaryExplorerCore.Sound.ISACT.ISACTHelper").GetMethod("GetPairedBanks")!.Invoke(null,new object[]{raw})!;
    if(pairType.GetProperty("ICBBank")!.GetValue(roundtrip)==null||pairType.GetProperty("ISBBank")!.GetValue(roundtrip)==null)throw new Exception("Pair roundtrip failed");
    Console.WriteLine("ISACT_PAIR_ROUNDTRIP_OK bytes="+raw.Length);return;
}
using var package=(IDisposable)Call(open,null,Path.GetFullPath(args[1]));dynamic pk=package;
if(args[0]=="meshidentity") {
    var from=T("LegendaryExplorerCore.Unreal.BinaryConverters.ObjectBinary").GetMethods().Single(m=>m.Name=="From"&&!m.IsGenericMethod);
    dynamic ex=pk.FindExport(args[2])??throw new Exception("Missing mesh");dynamic mesh=Call(from,null,(object)ex);
    Save(args[3],new{path=(string)ex.InstancedFullPath,materials=((int[])mesh.Materials).Select(i=>(string)pk.GetEntry(i).InstancedFullPath).ToArray(),origin=mesh.Origin.ToString(),rotation=mesh.RotOrigin.ToString()});return;
}
if(args[0]=="streammedia") {
    var ids=args[3].Split(',').Select(uint.Parse).ToHashSet();Directory.CreateDirectory(args[2]);var found=new HashSet<uint>();var rows=new List<object>();
    var from=T("LegendaryExplorerCore.Unreal.BinaryConverters.ObjectBinary").GetMethods().Single(m=>m.Name=="From"&&!m.IsGenericMethod);
    foreach(dynamic ex in pk.Exports) {
        if((string)ex.ClassName!="WwiseStream")continue;dynamic stream=Call(from,null,(object)ex);uint id=unchecked((uint)(int)stream.Id);if(!ids.Contains(id))continue;
        byte[] data;string? source=null;
        if((bool)stream.IsPCCStored)data=stream.EmbeddedData;
        else {source=stream.GetPathToAFC(null);if(source==null||!File.Exists(source))throw new Exception("AFC unresolved: "+stream.Filename);using var input=File.OpenRead(source);input.Position=stream.DataOffset;data=new byte[(int)stream.DataSize];input.ReadExactly(data);}
        if(data.Length<12||System.Text.Encoding.ASCII.GetString(data,0,4)!="RIFF")throw new Exception("Invalid source WEM");
        File.WriteAllBytes(Path.Combine(args[2],id+".wem"),data);found.Add(id);rows.Add(new{id,path=(string)ex.InstancedFullPath,source,bytes=data.Length,sha256=Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(data))});
    }
    Save(Path.Combine(args[2],"streams.json"),rows);if(!found.SetEquals(ids))throw new Exception("Some source media IDs unresolved: "+string.Join(',',ids.Except(found)));Console.WriteLine("STREAM_MEDIA_EXTRACTED "+found.Count);return;
}
if(args[0]=="bankowner") {
    dynamic ex=pk.FindExport(args[2])??throw new Exception("Missing event");
    dynamic relationships=((IEnumerable)ex.GetProperties()).Cast<dynamic>().Single(p=>p.Name.ToString()=="Relationships");
    dynamic prop=((IEnumerable)relationships.Properties).Cast<dynamic>().Single(p=>p.Name.ToString()=="Bank");dynamic bank=pk.GetEntry((int)prop.Value);
    if((int)bank.UIndex<0) {
        using var cache=(IDisposable)Activator.CreateInstance(T("LegendaryExplorerCore.Packages.PackageCache"))!;
        bank=Call(T("LegendaryExplorerCore.Packages.CloningImportingAndRelinking.EntryImporter").GetMethod("ResolveImport")!,null,(object)bank,cache,"INT",false,null,args[3]);
        if(bank==null)throw new Exception("Imported bank could not resolve");
    }
    Console.WriteLine("BANK_OWNER="+(string)bank.FileRef.FilePath);return;
}
if(args[0]=="eventid") {
    var from=T("LegendaryExplorerCore.Unreal.BinaryConverters.ObjectBinary").GetMethods().Single(m=>m.Name=="From"&&!m.IsGenericMethod);
    dynamic ex=pk.FindExport(args[2])??throw new Exception("Mapped Wwise event missing");if((string)ex.ClassName!="WwiseEvent")throw new Exception("Expected WwiseEvent");
    object? idProperty=((IEnumerable)ex.GetProperties()).Cast<dynamic>().FirstOrDefault(p=>p.Name.ToString()=="Id");
    uint id=idProperty!=null?unchecked((uint)(int)((dynamic)idProperty).Value):(uint)((dynamic)Call(from,null,(object)ex)).WwiseEventID;
    Console.WriteLine("EVENT_ID="+id);return;
}
if(args[0]=="nametlk") {
    string output=Path.GetFullPath(args[2]);
    if(!output.StartsWith(Path.Combine(root,"work")+Path.DirectorySeparatorChar,StringComparison.OrdinalIgnoreCase)||File.Exists(output))throw new Exception("Fresh project-local name TLK required");
    dynamic ex=((IEnumerable)pk.Exports).Cast<dynamic>().Single(e=>(string)e.ClassName=="BioTlkFile"&&(string)e.ObjectName.Name=="GlobalTlk_tlk");
    var st=T("LegendaryExplorerCore.TLK.TLKStringRef");var list=(IList)Activator.CreateInstance(typeof(List<>).MakeGenericType(st))!;
    list.Add(Activator.CreateInstance(st,new object[]{19871001,"LE1 Weapon Audio Restoration - AWM Full",1,-1})!);
    var ht=T("LegendaryExplorerCore.TLK.ME1.HuffmanCompression");object huffman=Activator.CreateInstance(ht)!;
    ht.GetMethods().Single(m=>m.Name=="LoadInputData"&&m.GetParameters()[0].ParameterType!=typeof(string)).Invoke(huffman,new object[]{list});
    foreach(dynamic tlk in ((IEnumerable)pk.Exports).Cast<dynamic>().Where(e=>(string)e.ClassName=="BioTlkFile"))Call(ht.GetMethod("SerializeTalkfileToExport")!,huffman,(object)tlk,false);
    dynamic talk=Activator.CreateInstance(T("LegendaryExplorerCore.TLK.ME1.ME1TalkFile"),new object[]{(object)ex})!;
    string value=(string)Call(talk.GetType().GetMethod("FindDataById"),talk,19871001,false,true,true,true);
    if(value!="LE1 Weapon Audio Restoration - AWM Full")throw new Exception("Name TLK roundtrip failed");
    Call(T("LegendaryExplorerCore.Packages.PackageSaver").GetMethod("Save")!,null,(object)pk,output);
    Save(args[3],new{output,id=19871001,text=value,exports=(int)pk.ExportCount,imports=(int)pk.ImportCount,generatedFromOfficialBlankTemplate=true});Console.WriteLine("NAME_TLK_OK");return;
}
if(args[0]=="playermetadata") {
    var output=Path.GetFullPath(args[2]);if(!output.StartsWith(Path.Combine(root,"work")+Path.DirectorySeparatorChar,StringComparison.OrdinalIgnoreCase)||File.Exists(output))throw new Exception("Fresh player metadata output required");
    var jobs=JsonDocument.Parse(File.ReadAllText(args[3])).RootElement.EnumerateArray().ToArray();
    var baseline=((IEnumerable)pk.Exports).Cast<dynamic>().ToDictionary(e=>(string)e.InstancedFullPath,e=>Convert.ToHexString(System.Security.Cryptography.SHA256.HashData((byte[])e.Data)));
    dynamic Prop(dynamic ex,string name)=>((IEnumerable)ex.GetProperties()).Cast<dynamic>().Single(p=>p.Name.ToString()==name);
    dynamic Name(string name)=>Activator.CreateInstance(T("LegendaryExplorerCore.Unreal.NameReference"),new object[]{name,0})!;
    dynamic Clone(dynamic ex,string name) {var m=T("LegendaryExplorerCore.Packages.CloningImportingAndRelinking.EntryCloner").GetMethods().Single(m=>m.Name=="CloneEntry").MakeGenericMethod(((object)ex).GetType());dynamic copy=Call(m,null,(object)ex,null,true,int.MaxValue);copy.ObjectName=Name(name);return copy;}
    using var dest=(IDisposable)Call(T("LegendaryExplorerCore.Packages.MEPackageHandler").GetMethod("CreateAndOpenPackage")!,null,output,pk.Game,false);dynamic dp=dest;
    using var cache=(IDisposable)Activator.CreateInstance(T("LegendaryExplorerCore.Packages.PackageCache"))!;
    dynamic options=Activator.CreateInstance(T("LegendaryExplorerCore.Packages.CloningImportingAndRelinking.RelinkerOptionsPackage"),new object[]{cache})!;
    options.ImportExportDependencies=true;options.GenerateImportsForGlobalFiles=true;options.PortExportsAsImportsWhenPossible=true;options.PortImportsMemorySafe=true;
    var importer=T("LegendaryExplorerCore.Packages.CloningImportingAndRelinking.EntryImporter").GetMethod("ImportAndRelinkEntries")!;
    var mode=Enum.Parse(T("LegendaryExplorerCore.Packages.CloningImportingAndRelinking.EntryImporter+PortingOption"),"AddSingularAsChild");
    var routes=new List<object>();var privateEntries=new List<object>();var expectedTemplates=new Dictionary<string,int>();var sourceAppearances=new Dictionary<string,object>();
    foreach(var job in jobs) {
        string id=job.GetProperty("bank").GetString()!,category=job.GetProperty("categories")[0].GetString()!;
        string code=category switch {"Assault_Rifle"=>"ASL","Pistol"=>"PST","Shotgun"=>"BLS","Sniper_Rifle"=>"SNP",_=>throw new Exception("Unsupported player category")};
        string sourcePath="BIOG_WPN_ALL_MASTER_L.Appearance."+category+".Default_WPN_"+code+"_Appr";
        dynamic original=pk.FindExport(sourcePath)??throw new Exception("Missing category appearance "+sourcePath);
        sourceAppearances[sourcePath]=Read((object)Prop(original,"m_variants"));
        dynamic app=Clone(original,"WARP_"+id+"_Appearance");dynamic props=app.GetProperties();dynamic specs=((IEnumerable)props).Cast<dynamic>().Single(p=>p.Name.ToString()=="m_vfxSpecs");
        var vfxMap=new Dictionary<int,int>();var muzzleMap=new Dictionary<int,int>();var entries=new List<object>();
        foreach(dynamic spec in specs)foreach(dynamic p in spec.Properties) {
            if(p.Name.ToString()!="m_appearance")continue;int vfxId=p.Value;if(vfxId<=0)throw new Exception("VFX must be available in merged source");
            if(!vfxMap.ContainsKey(vfxId)) {
                dynamic vfx=Clone(pk.GetEntry(vfxId),"WARP_"+id+"_VFX_"+vfxMap.Count);dynamic vp=vfx.GetProperties();dynamic muzzle=((IEnumerable)vp).Cast<dynamic>().Single(p=>p.Name.ToString()=="vfxMuzzleFlash");int oldMuzzle=muzzle.Value;
                if(oldMuzzle<=0)throw new Exception("Muzzle template not available");
                if(!muzzleMap.ContainsKey(oldMuzzle)) {dynamic m=Clone(pk.GetEntry(oldMuzzle),"WARP_"+id+"_Muzzle_"+muzzleMap.Count);muzzleMap[oldMuzzle]=m.UIndex;entries.Add(m);expectedTemplates[(string)m.ObjectName.Name]=Array.IndexOf(jobs,job);}
                muzzle.Value=muzzleMap[oldMuzzle];vfx.WriteProperties(vp);vfxMap[vfxId]=vfx.UIndex;entries.Add(vfx);
            }
            p.Value=vfxMap[vfxId];
        }
        app.WriteProperties(props);entries.Add(app);
        foreach(dynamic entry in entries) {object?[] ps={mode,(object)entry,(object)dp,null,true,(object)options,null};importer.Invoke(null,ps);((dynamic)ps[6]!).SetForcedExportFlag(false);}
        routes.Add(new{bank=id,mesh=job.GetProperty("mesh").GetString(),category,sourcePath,appearance=Path.GetFileNameWithoutExtension(output)+".WARP_"+id+"_Appearance",variants=(int)Prop(app,"m_variants").Count,vfxSpecs=(int)specs.Count,vfx=vfxMap.Count,muzzles=muzzleMap.Count});
    }
    dynamic oldRoot=((IEnumerable)dp.Imports).Cast<dynamic>().Single(e=>(string)e.InstancedFullPath=="snd_xmods");
    dynamic audioRoot=Activator.CreateInstance(T("LegendaryExplorerCore.Packages.ImportEntry"),new object[]{(object)dp,(object)oldRoot})!;audioRoot.ObjectName=Name("WAR_PlayerAudio");dp.AddImport(audioRoot);
    dynamic cueBasis=((IEnumerable)dp.Imports).Cast<dynamic>().First(e=>(string)e.ClassName=="SoundCue");
    var cueIds=new Dictionary<string,int>();foreach(var job in jobs) {string bank=job.GetProperty("bank").GetString()!;dynamic imp=Activator.CreateInstance(T("LegendaryExplorerCore.Packages.ImportEntry"),new object[]{(object)dp,(object)cueBasis})!;imp.ObjectName=Name(job.GetProperty("eventName").GetString()!);imp.idxLink=audioRoot.UIndex;dp.AddImport(imp);cueIds[bank]=imp.UIndex;}
    foreach(var kv in expectedTemplates) {dynamic ex=dp.FindExport(kv.Key);dynamic props=ex.GetProperties();dynamic cue=((IEnumerable)props).Cast<dynamic>().Single(p=>p.Name.ToString()=="oSoundCue");cue.Value=cueIds[jobs[kv.Value].GetProperty("bank").GetString()!];ex.WriteProperties(props);}
    var changed=baseline.Where(kv=>kv.Value!=Convert.ToHexString(System.Security.Cryptography.SHA256.HashData((byte[])pk.FindExport(kv.Key).Data))).Select(kv=>kv.Key).ToArray();
    var classes=((IEnumerable)dp.Exports).Cast<dynamic>().GroupBy(e=>(string)e.ClassName).ToDictionary(g=>g.Key,g=>g.Count());
    int expected=jobs.Length+2*expectedTemplates.Count;
    if(changed.Length!=0||dp.ExportCount!=expected||classes.GetValueOrDefault("BioAppearanceItemWeapon")!=jobs.Length||classes.GetValueOrDefault("BioVFXTemplate")!=expectedTemplates.Count||classes.GetValueOrDefault("BioWeaponVFXAppearance")!=expectedTemplates.Count)throw new Exception("Player metadata boundary failed");
    var issues=((IEnumerable)options.RelinkReport).Cast<object>().Select(x=>x.ToString()).ToArray();if(issues.Length>0)throw new Exception("Unresolved metadata relinks");
    Directory.CreateDirectory(Path.GetDirectoryName(output)!);Call(T("LegendaryExplorerCore.Packages.PackageSaver").GetMethod("Save")!,null,(object)dp,output);
    Save(args[4],new{output,routes,classes,sourceAppearances,originalExportsChanged=changed,allAmmoMuzzlesMapped=true,installed=false});Console.WriteLine("PLAYER_METADATA_OK exports="+dp.ExportCount);return;
}
if(args[0]=="audiometadata") {
    var output=Path.GetFullPath(args[2]);if(!output.StartsWith(Path.Combine(root,"work")+Path.DirectorySeparatorChar,StringComparison.OrdinalIgnoreCase)||File.Exists(output))throw new Exception("Fresh local metadata output required");
    var before=((IEnumerable)pk.Exports).Cast<dynamic>().ToDictionary(e=>(string)e.InstancedFullPath,e=>Convert.ToHexString(System.Security.Cryptography.SHA256.HashData((byte[])e.Data)));
    dynamic FindImport(string path)=>((IEnumerable)pk.Imports).Cast<dynamic>().Single(e=>(string)e.InstancedFullPath==path);
    dynamic Name(string name)=>Activator.CreateInstance(T("LegendaryExplorerCore.Unreal.NameReference"),new object[]{name,0})!;
    dynamic rootImport=Activator.CreateInstance(T("LegendaryExplorerCore.Packages.ImportEntry"),new object[]{(object)pk,(object)FindImport("snd_xmods")})!;rootImport.ObjectName=Name("WAR_ModelAudio");pk.AddImport(rootImport);
    var expected=new HashSet<string>();var links=new List<object>();
    foreach(string model in new[]{"Avenger","Mattock"}) {
        dynamic cueImport=Activator.CreateInstance(T("LegendaryExplorerCore.Packages.ImportEntry"),new object[]{(object)pk,(object)FindImport("snd_xmods.c_snd_assault_generic")})!;
        cueImport.ObjectName=Name("c_war_"+model.ToLowerInvariant()+"_fire");cueImport.idxLink=rootImport.UIndex;pk.AddImport(cueImport);
        string path="WAR_"+model+"_Muzzle_0";dynamic ex=pk.FindExport(path);if(ex==null)throw new Exception("Generic template missing");
        dynamic props=ex.GetProperties();dynamic cue=((IEnumerable)props).Cast<dynamic>().Single(p=>p.Name.ToString()=="oSoundCue");
        if((string)pk.GetEntry((int)cue.Value).InstancedFullPath!="snd_xmods.c_snd_assault_generic")throw new Exception("Unexpected generic cue baseline");
        cue.Value=cueImport.UIndex;ex.WriteProperties(props);expected.Add(path);links.Add(new{template=path,cue=(string)cueImport.InstancedFullPath});
    }
    var changed=before.Where(kv=>kv.Value!=Convert.ToHexString(System.Security.Cryptography.SHA256.HashData((byte[])pk.FindExport(kv.Key).Data))).Select(kv=>kv.Key).ToArray();
    if(pk.ExportCount!=27||!changed.ToHashSet().SetEquals(expected))throw new Exception("Metadata audio diff exceeded two generic templates");
    Directory.CreateDirectory(Path.GetDirectoryName(output)!);Call(T("LegendaryExplorerCore.Packages.PackageSaver").GetMethod("Save")!,null,(object)pk,output);
    Save(args[3],new{output,changed,links,exports=(int)pk.ExportCount,installed=false});Console.WriteLine("AUDIO_METADATA_TWO_GENERIC_CUES_OK");return;
}
if(args[0] is "audioprototype" or "playeraudio") {
    var output=Path.GetFullPath(args[2]);if(!output.StartsWith(Path.Combine(root,"work")+Path.DirectorySeparatorChar,StringComparison.OrdinalIgnoreCase)||File.Exists(output))throw new Exception("Fresh local audio package required");
    Directory.CreateDirectory(Path.GetDirectoryName(output)!);
    var before=((IEnumerable)pk.Exports).Cast<dynamic>().ToDictionary(e=>(string)e.InstancedFullPath,e=>Convert.ToHexString(System.Security.Cryptography.SHA256.HashData((byte[])e.Data)));
    var from=T("LegendaryExplorerCore.Unreal.BinaryConverters.ObjectBinary").GetMethods().Single(m=>m.Name=="From"&&!m.IsGenericMethod);
    dynamic Prop(dynamic ex,string name)=>((IEnumerable)ex.GetProperties()).Cast<dynamic>().Single(p=>p.Name.ToString()==name);
    void WriteProp(dynamic ex,dynamic prop){dynamic properties=ex.GetProperties();properties.AddOrReplaceProp(prop);ex.WriteProperties(properties);}
    dynamic Name(string name)=>Activator.CreateInstance(T("LegendaryExplorerCore.Unreal.NameReference"),new object[]{name,0})!;
    dynamic Clone(dynamic ex,string name,bool tree=false) {
        var method=T("LegendaryExplorerCore.Packages.CloningImportingAndRelinking.EntryCloner").GetMethods().Single(m=>m.Name==(tree?"CloneTree":"CloneEntry")).MakeGenericMethod(((object)ex).GetType());
        dynamic copy=tree?Call(method,null,(object)ex,true):Call(method,null,(object)ex,null,true,int.MaxValue);copy.ObjectName=Name(name);return copy;
    }
    using var destination=(IDisposable)Call(T("LegendaryExplorerCore.Packages.MEPackageHandler").GetMethod("CreateAndOpenPackage")!,null,output,pk.Game,false);dynamic dp=destination;
    using var cache=(IDisposable)Activator.CreateInstance(T("LegendaryExplorerCore.Packages.PackageCache"))!;
    dynamic options=Activator.CreateInstance(T("LegendaryExplorerCore.Packages.CloningImportingAndRelinking.RelinkerOptionsPackage"),new object[]{cache})!;
    options.ImportExportDependencies=true;options.GenerateImportsForGlobalFiles=true;options.PortExportsAsImportsWhenPossible=false;options.PortImportsMemorySafe=true;
    var mode=Enum.Parse(T("LegendaryExplorerCore.Packages.CloningImportingAndRelinking.EntryImporter+PortingOption"),"AddSingularAsChild");
    var import=T("LegendaryExplorerCore.Packages.CloningImportingAndRelinking.EntryImporter").GetMethod("ImportAndRelinkEntries")!;
    var rows=new List<object>();
    var audioJobs=args[0]=="playeraudio"?JsonDocument.Parse(File.ReadAllText(args[5])).RootElement.EnumerateArray().Select(j=>(model:j.GetProperty("id").GetString()!,bank:j.GetProperty("bank").GetString()!,eventName:j.GetProperty("eventName").GetString()!,category:j.GetProperty("categories")[0].GetString()!)).ToArray():new[]{(model:"avenger",bank:"war_avenger",eventName:"c_war_avenger_fire",category:"Assault_Rifle"),(model:"mattock",bank:"war_mattock",eventName:"c_war_mattock_fire",category:"Assault_Rifle")};
    foreach(var audioJob in audioJobs) {
        string model=audioJob.model,eventName=audioJob.eventName,bank=audioJob.bank;
        string stockCue=audioJob.category switch {"Pistol"=>"c_snd_pistol_genric","Shotgun"=>"c_snd_shotgun_generic","Sniper_Rifle"=>"c_snd_sniper",_=>"c_snd_assault_generic"};
        dynamic cue=Clone(pk.FindExport(stockCue),eventName,true);
        dynamic attenuation=pk.GetEntry((int)Prop(cue,"FirstNode").Value);
        dynamic wave=Clone(pk.FindExport("snd_xmods:"+stockCue),bank+":"+eventName);
        dynamic children=Prop(attenuation,"ChildNodes");if((int)children.Count!=1)throw new Exception("Unexpected attenuation tree");children[0].Value=wave.UIndex;WriteProp(attenuation,children);
        byte[] payload=File.ReadAllBytes(Path.Combine(args[3],bank+".bin"));dynamic binary=Call(from,null,(object)wave);binary.RawData=payload;wave.WriteBinary(binary);
        dynamic pair=T("LegendaryExplorerCore.Sound.ISACT.ISACTHelper").GetMethod("GetPairedBanks")!.Invoke(null,new object[]{payload})!;
        dynamic sample=((IEnumerable)pair.ISBBank.GetAllBankChunks()).Cast<dynamic>().Single(c=>((object)c).GetType().Name=="SampleInfoBankChunk");
        dynamic duration=Prop(wave,"Duration");duration.Value=(float)sample.TimeLength/1000f;WriteProp(wave,duration);
        if(((IEnumerable)cue.GetProperties()).Cast<dynamic>().Any(p=>p.Name.ToString()=="PitchMultiplier")){dynamic pitch=Prop(cue,"PitchMultiplier");pitch.Value=1f;WriteProp(cue,pitch);}
        cue.SetForcedExportFlag(false);wave.SetForcedExportFlag(false);attenuation.SetForcedExportFlag(false);
        object?[] parameters={mode,(object)cue,(object)dp,null,true,(object)options,null};import.Invoke(null,parameters);
        rows.Add(new{model,eventName,waveName=bank+":"+eventName,payloadBytes=payload.Length,duration=(float)duration.Value,sourceVolumeRetained=true,pitch=1f});
    }
    var changed=before.Where(kv=>kv.Value!=Convert.ToHexString(System.Security.Cryptography.SHA256.HashData((byte[])pk.FindExport(kv.Key).Data))).Select(kv=>kv.Key).ToArray();
    var classes=((IEnumerable)dp.Exports).Cast<dynamic>().GroupBy(e=>(string)e.ClassName).ToDictionary(g=>g.Key,g=>g.Count());
    if(changed.Length!=0||dp.ExportCount!=audioJobs.Length*3||classes.GetValueOrDefault("SoundCue")!=audioJobs.Length||classes.GetValueOrDefault("SoundNodeWave")!=audioJobs.Length||classes.GetValueOrDefault("SoundNodeAttenuation")!=audioJobs.Length)throw new Exception("Audio export boundary failed");
    if(((IEnumerable)options.RelinkReport).Cast<object>().Any())throw new Exception("Audio relink issues");
    Call(T("LegendaryExplorerCore.Packages.PackageSaver").GetMethod("Save")!,null,(object)dp,output);
    Save(args[4],new{output,rows,classes,sourceExportsChanged=changed,installed=false,playbackVerified=false});Console.WriteLine("LOCAL_AUDIO_PROTOTYPE_OK");return;
}
if(args[0]=="waveaudit") {
    Directory.CreateDirectory(args[2]);var rows=new List<object>();
    var from=T("LegendaryExplorerCore.Unreal.BinaryConverters.ObjectBinary").GetMethods().Single(m=>m.Name=="From"&&!m.IsGenericMethod);
    foreach(dynamic ex in pk.Exports) {
        if((string)ex.ClassName!="SoundNodeWave")continue;
        if(args.Length>3&&!((string)ex.InstancedFullPath).Contains(args[3],StringComparison.OrdinalIgnoreCase))continue;
        dynamic wave=Call(from,null,(object)ex);byte[] raw=wave.RawData;
        if(raw.Length==0)continue;
        string filename=ex.UIndex+".bin";File.WriteAllBytes(Path.Combine(args[2],filename),raw);
        object pair=T("LegendaryExplorerCore.Sound.ISACT.ISACTHelper").GetMethod("GetPairedBanks")!.Invoke(null,new object[]{raw})!;
        var banks=new Dictionary<string,object>();foreach(string key in new[]{"ICBBank","ISBBank"}) {
            dynamic bank=pair.GetType().GetProperty(key)!.GetValue(pair)!;
            var chunks=new List<object>();foreach(dynamic c in bank.GetAllBankChunks()) {
                var fields=new Dictionary<string,string?>();foreach(var f in ((object)c).GetType().GetFields(BindingFlags.Public|BindingFlags.Instance)) {object? v=f.GetValue(c);if(v==null||v is string||v.GetType().IsPrimitive||v.GetType().IsEnum)fields[f.Name]=v?.ToString();}
                chunks.Add(new{type=((object)c).GetType().FullName,name=(string)c.ChunkName,display=(string)c.ToChunkDisplay(),fields});
            }banks[key]=chunks;
        }
        rows.Add(new{path=(string)ex.InstancedFullPath,filename,bytes=raw.Length,banks});
    }Save(Path.Combine(args[2],"waves.json"),rows);Console.WriteLine("WAVES "+rows.Count);return;
}
if(args[0]=="saveaudit") {
    var from=T("LegendaryExplorerCore.Unreal.BinaryConverters.ObjectBinary").GetMethods().Single(m=>m.Name=="From"&&!m.IsGenericMethod);
    var flagType=T("LegendaryExplorerCore.Unreal.UnrealFlags+EPropertyFlags");
    ulong bioSave=Convert.ToUInt64(Enum.Parse(flagType,"BioSave"));ulong transient=Convert.ToUInt64(Enum.Parse(flagType,"Transient"));
    if(bioSave!=0x2000000000000000UL)throw new Exception("BioSave flag differs from captured native mask");
    List<Dictionary<string,object?>> Fields(string className) {
        var result=new List<Dictionary<string,object?>>();object? ownerObject=pk.FindExport(className);
        if(ownerObject is null)throw new Exception("Missing class: "+className);
        while(ownerObject is not null) {
            dynamic owner=ownerObject;if((int)owner.UIndex<=0)break;
            foreach(dynamic entry in pk.Exports) {
                string type=entry.ClassName;if((int)entry.idxLink!=(int)owner.UIndex||!type.EndsWith("Property"))continue;
                dynamic prop=Call(from,null,(object)entry);ulong flags=Convert.ToUInt64((object)prop.PropertyFlags);
                result.Add(new(){["name"]=entry.ObjectName.ToString(),["path"]=entry.InstancedFullPath,["owner"]=owner.InstancedFullPath,["type"]=type,["flags"]=prop.PropertyFlags.ToString(),["flagsHex"]=$"0x{flags:X16}",["bioSave"]=(flags&bioSave)!=0,["transient"]=(flags&transient)!=0});
            }
            int parent=owner.idxSuperClass;ownerObject=parent>0?(object?)pk.GetEntry(parent):null;
        }return result;
    }
    var schemas=new Dictionary<string,object>();
    foreach(var pair in new[]{("BioItemXModdableSaveObject","BioItemWeaponRanged"),("BioItemXModSaveObject","BioItemXMod"),("BioInventorySaveObject","BioInventory"),("BioPlayerControllerSaveObject","BioPlayerController"),("BioPawnBehaviorSaveObject","BioPawnBehavior")}) {
        var fields=Fields(pair.Item1);var source=Fields(pair.Item2);
        var copied=fields.Where(p=>(bool)p["bioSave"]!).Select(p=>new{target=p,source=source.FirstOrDefault(s=>Equals(s["name"],p["name"]))}).ToArray();
        if(pair.Item1=="BioItemXModdableSaveObject"&&copied.Any(p=>p.source==null))throw new Exception("Item save field lacks source counterpart");
        schemas[pair.Item1]=new{sourceClass=pair.Item2,fields,automaticallyCopiedFields=copied.Where(p=>p.source!=null),taggedFieldsWithoutSource=copied.Where(p=>p.source==null).Select(p=>p.target),appearanceFieldPresent=fields.Any(p=>Equals(p["name"],"m_oAppearance")),privateRouteFieldPresent=fields.Any(p=>((string)p["name"]!).Contains("WAR_")||new[]{"RoutedItem","Original","Routed","RoutedPawn","LiveSwitch"}.Contains((string)p["name"]!))};
    }
    var state=Fields("WAR_LiveRouteState");var cheat=Fields("WAR_LiveCheatManager").Where(p=>Equals(p["owner"],"WAR_LiveCheatManager")).ToArray();
    dynamic stateBinary=Call(from,null,(object)pk.FindExport("WAR_LiveRouteState"));
    var itemFields=Fields("BioItemWeaponRanged");
    Save(args[2],new{package=Path.GetFullPath(args[1]),packageSha256=Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(File.ReadAllBytes(args[1]))),bioSaveMask=$"0x{bioSave:X16}",nativeRule="CopyTo/FromSaveObject filters save-object class fields by BioSave, then resolves matching source/target property by name",schemas,itemAppearance=itemFields.Single(p=>Equals(p["name"],"m_oAppearance")),routeState=new{classFlags=stateBinary.ClassFlags.ToString(),fields=state},cheatManagerOwnFields=cheat,runtimeSaveLoadTested=false,gameOrSaveFilesWritten=false});
    if(state.Any(p=>!(bool)p["transient"]!|| (bool)p["bioSave"]!)||cheat.Any(p=>!(bool)p["transient"]!||(bool)p["bioSave"]!))throw new Exception("Route state is not exclusively transient");Console.WriteLine("SAVE_SCHEMA_AUDIT_OK");return;
}
if(args[0]=="propertyflags") {
    var from=T("LegendaryExplorerCore.Unreal.BinaryConverters.ObjectBinary").GetMethods().Single(m=>m.Name=="From"&&!m.IsGenericMethod);
    foreach(var name in args.Skip(2)) {dynamic property=Call(from,null,(object)pk.FindExport(name));Console.WriteLine(name+" flags="+property.PropertyFlags.ToString()+" data="+Convert.ToHexString((byte[])pk.FindExport(name).Data));}return;
}
if(args[0]=="selectorcheck") {
    dynamic controller=pk.FindExport("Default__BioPlayerController");dynamic prop=((IEnumerable)controller.GetProperties()).Cast<dynamic>().Single(p=>p.Name.ToString()=="CheatClass");
    string selected=pk.GetEntry((int)prop.Value).InstancedFullPath;string expected=args.Length>3?args[3]:"BioCheatManager";bool matches=selected==expected;
    Save(args[2],new{matches,selected,expected});if(!matches)throw new Exception("Unexpected cheat manager detected; preserve it and do not install this diagnostic");Console.WriteLine(expected=="BioCheatManager"?"STOCK_CHEAT_SELECTOR_CONFIRMED":"CHEAT_SELECTOR_CONFIRMED="+expected);return;
}
if(args[0] is "classprototype" or "classreplace") {
    var path=Path.GetFullPath(args[1]);if(!path.StartsWith(Path.Combine(root,"work")+Path.DirectorySeparatorChar,StringComparison.OrdinalIgnoreCase))throw new Exception("Local prototype only");
    var before=((IEnumerable)pk.Exports).Cast<dynamic>().ToDictionary(e=>(string)e.InstancedFullPath,e=>Convert.ToHexString(System.Security.Cryptography.SHA256.HashData((byte[])e.Data)));
    var opts=Activator.CreateInstance(T("LegendaryExplorerCore.UnrealScript.UnrealScriptOptionsPackage"))!;opts.GetType().GetProperty("GamePathOverride")!.SetValue(opts,Path.GetFullPath(args[4]));
    using var lib=(IDisposable)Activator.CreateInstance(T("LegendaryExplorerCore.UnrealScript.FileLib"),new object[]{(object)pk,false})!;
    if(!(bool)lib.GetType().GetMethod("Initialize")!.Invoke(lib,new object[]{opts,false})!)throw new Exception("FileLib init failed");
    using var cache=(IDisposable)Activator.CreateInstance(T("LegendaryExplorerCore.Packages.PackageCache"))!;
    var className=args.Length>5?args[5]:"WAR_CheatManager";
    var result=T("LegendaryExplorerCore.UnrealScript.UnrealScriptCompiler").GetMethod("CompileClass")!.Invoke(null,new object?[]{(object)pk,File.ReadAllText(args[2]),lib,opts,args[0]=="classreplace"?(object)pk.FindExport(className):null,null,cache,className})!;
    var log=result.GetType().GetField("Item2")!.GetValue(result)!;var errors=(bool)log.GetType().GetProperty("HasErrors")!.GetValue(log)!;
    var changed=before.Where(kv=>kv.Value!=Convert.ToHexString(System.Security.Cryptography.SHA256.HashData((byte[])pk.FindExport(kv.Key).Data))).Select(kv=>kv.Key).ToArray();
    Save(args[3],new{errors,log=log.ToString(),existingMetadataChanged=changed,exports=(int)pk.ExportCount});
    var unrelated=changed.Where(n=>args[0]!="classreplace"||(n!=className&&!n.StartsWith(className+".")&&n!="Default__"+className&&!n.StartsWith("Default__"+className+"."))).ToArray();
    if(errors||unrelated.Length!=0)throw new Exception("Class prototype compile failed: "+log);
    Call(T("LegendaryExplorerCore.Packages.PackageSaver").GetMethod("Save")!,null,(object)pk,path);Console.WriteLine("ISOLATED_CLASS_COMPILED");return;
}
if(args[0]=="portpartition") {
    var output=Path.GetFullPath(args[2]);if(!output.StartsWith(Path.Combine(root,"work")+Path.DirectorySeparatorChar,StringComparison.OrdinalIgnoreCase))throw new Exception("Local metadata package only");
    Directory.CreateDirectory(Path.GetDirectoryName(output)!);
    using var dest=(IDisposable)Call(T("LegendaryExplorerCore.Packages.MEPackageHandler").GetMethod("CreateAndOpenPackage")!,null,output,pk.Game,false);dynamic dp=dest;
    using var cache=(IDisposable)Activator.CreateInstance(T("LegendaryExplorerCore.Packages.PackageCache"))!;
    dynamic options=Activator.CreateInstance(T("LegendaryExplorerCore.Packages.CloningImportingAndRelinking.RelinkerOptionsPackage"),new object[]{cache})!;
    options.ImportExportDependencies=true;options.GenerateImportsForGlobalFiles=true;options.PortExportsAsImportsWhenPossible=true;options.PortImportsMemorySafe=true;
    var importer=T("LegendaryExplorerCore.Packages.CloningImportingAndRelinking.EntryImporter");var method=importer.GetMethod("ImportAndRelinkEntries")!;
    object mode=Enum.Parse(T("LegendaryExplorerCore.Packages.CloningImportingAndRelinking.EntryImporter+PortingOption"),"AddSingularAsChild");
    var entries=((IEnumerable)pk.Exports).Cast<dynamic>().Where(e=>((string)e.ObjectName.Name).StartsWith("WAR_")).OrderBy(e=>(string)e.ClassName=="BioVFXTemplate"?0:(string)e.ClassName=="BioWeaponVFXAppearance"?1:(string)e.ClassName=="BioAppearanceItemWeapon"?2:3).ToArray();
    foreach(dynamic ex in entries) {
        object?[] parameters={mode,(object)ex,(object)dp,null,true,(object)options,null};method.Invoke(null,parameters);dynamic target=parameters[6]!;target.SetForcedExportFlag(false);
    }
    dynamic tableExport=dp.FindExport("WAR_ModelAppearanceRoutes");dynamic table=Activator.CreateInstance(T("LegendaryExplorerCore.Unreal.Classes.Bio2DA"),new object[]{(object)tableExport})!;
    foreach(var model in new[]{"Avenger","Mattock"}) {string row=model=="Avenger"?"326":"324";dynamic cell=table[row,"Appearance"];cell.NameValue=(dynamic)Activator.CreateInstance(T("LegendaryExplorerCore.Unreal.NameReference"),new object[]{Path.GetFileNameWithoutExtension(output)+".WAR_"+model+"_Appearance",0})!;}
    table.Write2DAToExport(tableExport);
    var classes=((IEnumerable)dp.Exports).Cast<dynamic>().GroupBy(e=>(string)e.ClassName).ToDictionary(g=>g.Key,g=>g.Count());
    var bad=((IEnumerable)dp.Imports).Cast<dynamic>().Where(e=>((string)e.InstancedFullPath).Contains("WAR_")||((string)e.InstancedFullPath).Contains("Original_Materials")||((string)e.InstancedFullPath).Contains("PartitionFixture")).Select(e=>(string)e.InstancedFullPath).ToArray();
    var issues=((IEnumerable)options.RelinkReport).Cast<object>().Select(e=>e.ToString()).ToArray();
    Save(args[3],new{output,exports=(int)dp.ExportCount,imports=(int)dp.ImportCount,classes,badImports=bad,issues});
    if((int)dp.ExportCount!=27||bad.Length!=0||issues.Length!=0)throw new Exception("Metadata port exceeded its allowlist or has unresolved private references");
    Call(T("LegendaryExplorerCore.Packages.PackageSaver").GetMethod("Save")!,null,(object)dp,output);Console.WriteLine("PARTITION_METADATA_PORTED");return;
}
if(args[0]=="partitionprototype") {
    var output=Path.GetFullPath(args[2]);if(!output.StartsWith(Path.Combine(root,"work")+Path.DirectorySeparatorChar,StringComparison.OrdinalIgnoreCase))throw new Exception("Prototype must stay in project work");
    var sourceHash=Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(File.ReadAllBytes(args[1])));
    var original=((IEnumerable)pk.Exports).Cast<dynamic>().ToDictionary(ex=>(string)ex.InstancedFullPath,ex=>Convert.ToHexString(System.Security.Cryptography.SHA256.HashData((byte[])ex.Data)));
    dynamic Property(dynamic ex,string name)=>((IEnumerable)ex.GetProperties()).Cast<dynamic>().Single(p=>p.Name.ToString()==name);
    string Value(dynamic prop)=>JsonSerializer.Serialize(Read((object)prop));
    dynamic Clone(dynamic ex,string name) {
        var method=T("LegendaryExplorerCore.Packages.CloningImportingAndRelinking.EntryCloner").GetMethods().Single(m=>m.Name=="CloneEntry").MakeGenericMethod(((object)ex).GetType());
        dynamic copy=Call(method,null,(object)ex,null,true,int.MaxValue);
        copy.ObjectName=(dynamic)Activator.CreateInstance(T("LegendaryExplorerCore.Unreal.NameReference"),new object[]{name,0})!;
        return copy;
    }
    void AssertUnchangedExcept(dynamic a,dynamic b,string exception) {
        foreach(dynamic prop in a.GetProperties()) {string name=prop.Name.ToString();if(name==exception)continue;if(Value(prop)!=Value(Property(b,name)))throw new Exception("Unexpected property change: "+a.InstancedFullPath+" "+name);}
    }
    dynamic appearance=pk.FindExport("BIOG_WPN_ALL_MASTER_L.Appearance.Assault_Rifle.Default_WPN_ASL_Appr");if(appearance==null)throw new Exception("AWM Full appearance missing");
    var models=new List<object>();var modelSets=new List<HashSet<int>>();var routePaths=new Dictionary<int,string>();
    foreach(var model in new[]{"Avenger","Mattock"}) {
        dynamic copy=Clone(appearance,"WAR_"+model+"_Appearance");dynamic props=copy.GetProperties();dynamic specs=((IEnumerable)props).Cast<dynamic>().Single(p=>p.Name.ToString()=="m_vfxSpecs");
        var vfxMap=new Dictionary<int,int>();var templateMap=new Dictionary<int,int>();var links=new List<object>();var unique=new HashSet<int>{(int)copy.UIndex};
        foreach(dynamic spec in specs) foreach(dynamic prop in spec.Properties) {
            if(prop.Name.ToString()!="m_appearance")continue;int id=prop.Value;if(id==0)continue;
            if(!vfxMap.ContainsKey(id)) {
                dynamic originalVfx=pk.GetEntry(id);if(id<0)throw new Exception("VFX appearance must be available in source fixture");
                dynamic newVfx=Clone(originalVfx,"WAR_"+model+"_VFX_"+vfxMap.Count);dynamic vp=newVfx.GetProperties();
                dynamic muzzle=((IEnumerable)vp).Cast<dynamic>().Single(p=>p.Name.ToString()=="vfxMuzzleFlash");int templateId=muzzle.Value;
                if(templateId<=0)throw new Exception("Muzzle template missing from source fixture");
                if(!templateMap.ContainsKey(templateId)) {
                    dynamic template=pk.GetEntry(templateId);dynamic newTemplate=Clone(template,"WAR_"+model+"_Muzzle_"+templateMap.Count);
                    if(!((byte[])template.Data).SequenceEqual((byte[])newTemplate.Data))throw new Exception("Template payload changed during clone");
                    templateMap[templateId]=(int)newTemplate.UIndex;unique.Add((int)newTemplate.UIndex);
                    dynamic cue=Property(template,"oSoundCue");links.Add(new{sourceTemplate=(string)template.InstancedFullPath,privateTemplate=(string)newTemplate.InstancedFullPath,retainedCue=(string)pk.GetEntry((int)cue.Value).InstancedFullPath});
                }
                muzzle.Value=templateMap[templateId];newVfx.WriteProperties(vp);AssertUnchangedExcept(originalVfx,newVfx,"vfxMuzzleFlash");
                vfxMap[id]=(int)newVfx.UIndex;unique.Add((int)newVfx.UIndex);
            }
            prop.Value=vfxMap[id];
        }
        copy.WriteProperties(props);AssertUnchangedExcept(appearance,copy,"m_vfxSpecs");
        routePaths[model=="Avenger"?326:324]=(string)copy.InstancedFullPath;
        modelSets.Add(unique);models.Add(new{model,appearance=(string)copy.InstancedFullPath,variants=(int)Property(copy,"m_variants").Count,vfxSpecs=(int)specs.Count,vfxAppearances=vfxMap.Count,muzzleTemplates=templateMap.Count,privateExports=unique.Count,links});
    }
    if(modelSets[0].Overlaps(modelSets[1]))throw new Exception("Model-specific exports overlap");
    dynamic tableBasis=((IEnumerable)pk.Exports).Cast<dynamic>().First(ex=>(string)ex.ClassName=="Bio2DANumberedRows");
    dynamic routeExport=Clone(tableBasis,"WAR_ModelAppearanceRoutes");dynamic table=Activator.CreateInstance(T("LegendaryExplorerCore.Unreal.Classes.Bio2DA"))!;
    table.AddColumn("Appearance");
    foreach(var row in routePaths) {
        int rowIndex=table.AddRow(row.Key.ToString());object name=Activator.CreateInstance(T("LegendaryExplorerCore.Unreal.NameReference"),new object[]{row.Value,0})!;
        dynamic cell=Activator.CreateInstance(T("LegendaryExplorerCore.Unreal.Classes.Bio2DACell"),new object[]{name,(object)pk,0})!;table[rowIndex,0]=cell;
    }
    table.Write2DAToExport(routeExport);
    var changed=original.Where(kv=>kv.Value!=Convert.ToHexString(System.Security.Cryptography.SHA256.HashData((byte[])pk.FindExport(kv.Key).Data))).Select(kv=>kv.Key).ToArray();
    if(changed.Length!=0)throw new Exception("Original exports changed");
    Directory.CreateDirectory(Path.GetDirectoryName(output)!);Call(T("LegendaryExplorerCore.Packages.PackageSaver").GetMethod("Save")!,null,(object)pk,output);
    if(sourceHash!=Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(File.ReadAllBytes(args[1]))))throw new Exception("Source file changed");
    Save(args[3],new{source=Path.GetFullPath(args[1]),sourceHash,output,models,routeTable=(string)routeExport.InstancedFullPath,routeRows=routePaths,assignmentCandidate=new{nativeClass="BioGameEffectSetProperty",m_nmProperty="m_oAppearance",m_nmColumn="Appearance",rowIds=routePaths.Keys.ToArray(),notAttachedToGameProperties=true},originalExportsChanged=changed,disjoint=true,audioChanged=false,runtimeAssigned=false,installable=false});Console.WriteLine("PARTITION_PROTOTYPE_OK");return;
}
if(args[0]=="checkbaseline") {
    var expected=JsonSerializer.Deserialize<Dictionary<string,string>>(File.ReadAllText(args[2]))!;var actual=new Dictionary<string,string>();foreach(var kv in expected){dynamic ex=pk.FindExport(kv.Key);actual[kv.Key]=ex==null?"missing":Convert.ToHexString(System.Security.Cryptography.SHA256.HashData((byte[])ex.Data));}
    bool matches=expected.All(kv=>actual[kv.Key].Equals(kv.Value,StringComparison.OrdinalIgnoreCase));Save(args[3],new{matches,expected,actual});if(!matches)throw new Exception("Probe baseline differs; rebuild against the final modded installation before installing the probe");Console.WriteLine("BASELINE_MATCHES");return;
}
if(args[0]=="compare") {
    using var second=(IDisposable)Call(open,null,Path.GetFullPath(args[2]));dynamic other=second;
    var expected=args[4].Split(',',StringSplitOptions.RemoveEmptyEntries).ToHashSet();var changed=new List<string>();var added=new List<string>();
    foreach(dynamic ex in pk.Exports) {string path=ex.InstancedFullPath;dynamic match=other.FindExport(path);if(match==null)throw new Exception("Export removed: "+path);if(!((byte[])ex.Data).SequenceEqual((byte[])match.Data))changed.Add(path);}
    foreach(dynamic ex in other.Exports)if(pk.FindExport((string)ex.InstancedFullPath)==null)added.Add((string)ex.InstancedFullPath);
    Save(args[3],new{changed,added});if(added.Count>0||!changed.ToHashSet().SetEquals(expected))throw new Exception("Unexpected package diff");Console.WriteLine("PACKAGE_DIFF_OK");return;
}
if(args[0] is "memberdiff" or "livecheck" or "audiocheck" or "playercheck") {
    using var second=(IDisposable)Call(open,null,Path.GetFullPath(args[2]));dynamic other=second;
    var changed=new List<string>();var added=new List<string>();
    bool ignoreTrash=args[0]=="memberdiff" && args.Length>4 && args[4]=="ignore-trash";
    bool IsTrash(string path)=>ignoreTrash && path.Split('.')[0]=="ME3ExplorerTrashPackage";
    foreach(dynamic ex in pk.Exports){string path=ex.InstancedFullPath;if(IsTrash(path))continue;dynamic match=other.FindExport(path);if(match==null)throw new Exception("Original export removed: "+path);if(!((byte[])ex.Data).SequenceEqual((byte[])match.Data))changed.Add(path);}
    foreach(dynamic ex in other.Exports)if(!IsTrash((string)ex.InstancedFullPath) && pk.FindExport((string)ex.InstancedFullPath)==null)added.Add((string)ex.InstancedFullPath);
    dynamic original=pk.FindExport("Default__BioPlayerController");dynamic modified=other.FindExport("Default__BioPlayerController");
    var originalProps=((IEnumerable)original.GetProperties()).Cast<dynamic>().Where(p=>p.Name.ToString()!="CheatClass").Select(p=>Read((object)p)).ToArray();
    var modifiedProps=((IEnumerable)modified.GetProperties()).Cast<dynamic>().Where(p=>p.Name.ToString()!="CheatClass").Select(p=>Read((object)p)).ToArray();
    if(JsonSerializer.Serialize(originalProps)!=JsonSerializer.Serialize(modifiedProps))throw new Exception("Unexpected controller property change");
    if(args[0]=="playercheck") {
        var expected=new HashSet<string>{"BioItemEquippable.OnEquip","BioItemEquippable.OnUnequip","BioWeaponRanged.FireOn"};
        foreach(string optional in new[]{"Default__BioPlayerController","BioWeaponRanged.FireOff"})if(changed.Contains(optional))expected.Add(optional);
        var from=T("LegendaryExplorerCore.Unreal.BinaryConverters.ObjectBinary").GetMethods().Single(m=>m.Name=="From"&&!m.IsGenericMethod);
        var baseline=JsonSerializer.Deserialize<Dictionary<string,string>>(File.ReadAllText(Path.Combine(root,"src/live-route/BASELINE.json")))!;
        var fireOffHash=Convert.ToHexString(System.Security.Cryptography.SHA256.HashData((byte[])other.FindExport("BioWeaponRanged.FireOff").Data));
        if(fireOffHash!=baseline["BioWeaponRanged.FireOff"])throw new Exception("FireOff must be the exact original body");
        dynamic selected=((IEnumerable)modified.GetProperties()).Cast<dynamic>().Single(p=>p.Name.ToString()=="CheatClass");
        if((string)other.GetEntry((int)selected.Value).InstancedFullPath!="BioCheatManager")throw new Exception("Player build must restore stock cheat selector");
        dynamic stateClass=Call(from,null,(object)other.FindExport("WAR_PlayerRouteState"));
        Save(args[3],new{changed,added,expected,stateClassFlags=stateClass.ClassFlags.ToString(),originalFireOffExact=true,stockCheatSelector=true,playerOnly=true});
        if(!changed.ToHashSet().SetEquals(expected)||added.Count==0||added.Any(n=>n!="WAR_PlayerRouteState"&&!n.StartsWith("WAR_PlayerRouteState.")&&n!="Default__WAR_PlayerRouteState"&&!n.StartsWith("Default__WAR_PlayerRouteState.")))throw new Exception("Unexpected automatic player export changes");
        Console.WriteLine("PLAYER_ROUTE_DIFF_OK");return;
    }
    if(args[0] is "livecheck" or "audiocheck") {
        var expected=new[]{"Default__BioPlayerController","BioItemEquippable.OnEquip","BioItemEquippable.OnUnequip","BioWeaponRanged.FireOn","BioWeaponRanged.FireOff"};
        var prefixes=args[0]=="audiocheck"?new[]{"WAR_CheatManager","WAR_LiveRouteState","WAR_LiveCheatManager"}:new[]{"WAR_LiveRouteState","WAR_LiveCheatManager"};
        var from=T("LegendaryExplorerCore.Unreal.BinaryConverters.ObjectBinary").GetMethods().Single(m=>m.Name=="From"&&!m.IsGenericMethod);
        dynamic appearanceProperty=Call(from,null,(object)pk.FindExport("BioItem.m_oAppearance"));
        dynamic stateClass=Call(from,null,(object)other.FindExport("WAR_LiveRouteState"));
        var baselines=expected.Where(n=>n!="Default__BioPlayerController").ToDictionary(n=>n,n=>Convert.ToHexString(System.Security.Cryptography.SHA256.HashData((byte[])pk.FindExport(n).Data)));
        Save(args[3],new{changed,added,expected,originalFunctionHashes=baselines,appearancePropertyFlags=appearanceProperty.PropertyFlags.ToString(),stateClassFlags=stateClass.ClassFlags.ToString(),oldCheatFunctionsUnchanged=true});
        if(!changed.ToHashSet().SetEquals(expected)||added.Any(n=>!prefixes.Any(p=>n==p||n.StartsWith(p+".")||n=="Default__"+p||n.StartsWith("Default__"+p+"."))))throw new Exception("Unexpected live-route export changes");Console.WriteLine("LIVE_ROUTE_DIFF_OK");return;
    }
    if(ignoreTrash) {
        Save(args[3],new{changed,added,ignoredTrash=true});Console.WriteLine("MEMBER_DIFF_OK");return;
    }
    Save(args[3],new{changed,added,oldCheatFunctionsUnchanged=true});
    if(changed.Count!=1||changed[0]!="Default__BioPlayerController"||added.Count==0||added.Any(n=>n!="WAR_CheatManager"&&!n.StartsWith("WAR_CheatManager.")&&n!="Default__WAR_CheatManager"&&!n.StartsWith("Default__WAR_CheatManager.")))throw new Exception("Unexpected changes outside isolated console class and selector");Console.WriteLine("ISOLATED_CONSOLE_DIFF_OK");return;
}
if(args[0]=="references") {
    var checker=T("LegendaryExplorerCore.Packages.CloningImportingAndRelinking.EntryChecker");var method=checker.GetMethods().First(m=>m.Name=="CheckReferences"&&m.GetParameters()[1].ParameterType!=typeof(string));
    var report=Activator.CreateInstance(T("LegendaryExplorerCore.Packages.CloningImportingAndRelinking.ReferenceCheckPackage"))!;var dt=method.GetParameters()[2].ParameterType;
    var pars=dt.GetMethod("Invoke")!.GetParameters().Select(p=>System.Linq.Expressions.Expression.Parameter(p.ParameterType,p.Name)).ToArray();var callback=System.Linq.Expressions.Expression.Lambda(dt,System.Linq.Expressions.Expression.Constant("reference issue"),pars).Compile();
    Call(method,null,report,(object)pk,callback,Path.GetFileName(args[1]),new CancellationTokenSource());
    var findings=new Dictionary<string,string[]>();foreach(string name in new[]{"BlockingErrors","SignificantIssues","InfoWarnings"}){var list=(IEnumerable?)report.GetType().GetProperty(name,BindingFlags.Instance|BindingFlags.Public|BindingFlags.NonPublic)!.GetValue(report);findings[name]=list?.Cast<object>().Select(v=>v.ToString()!).ToArray()??Array.Empty<string>();}
    Save(args[2],findings);if(findings["BlockingErrors"].Length+findings["SignificantIssues"].Length>0)throw new Exception("Reference validation failed");Console.WriteLine("REFERENCES_OK");return;
}
if(args[0]=="banks") {
    var folder=Path.GetFullPath(args[2]);if(!folder.StartsWith(Path.Combine(root,"work")+Path.DirectorySeparatorChar,StringComparison.OrdinalIgnoreCase))throw new Exception("Commercial audio must stay inside work");Directory.CreateDirectory(folder);
    var from=T("LegendaryExplorerCore.Unreal.BinaryConverters.ObjectBinary").GetMethods().Single(m=>m.Name=="From"&&!m.IsGenericMethod);
    var parse=T("LegendaryExplorerCore.Unreal.BinaryConverters.ObjectBinary").GetMethods().Single(m=>m.Name=="From"&&m.IsGenericMethod).MakeGenericMethod(T("LegendaryExplorerCore.Unreal.BinaryConverters.WwiseBankParsed"));var banks=new List<object>();
    foreach(dynamic ex in pk.Exports) {string path=ex.InstancedFullPath;if((string)ex.ClassName!="WwiseBank"||(args.Length>3&&!path.Contains(args[3])))continue;
        dynamic bank=Call(from,null,(object)ex);byte[] bytes=bank.BnkFile;string target=Path.Combine(folder,path+".bnk");File.WriteAllBytes(target,bytes);
        dynamic parsed=Call(parse,null,(object)ex);var media=new List<object>();foreach(dynamic kv in parsed.EmbeddedFiles) {byte[] data=kv.Value;uint id=kv.Key;File.WriteAllBytes(Path.Combine(folder,id+".wem"),data);media.Add(new{id,bytes=data.Length,sha256=Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(data))});}
        var hirc=new List<object>();foreach(dynamic kv in parsed.HIRCObjects) {object obj=kv.Value;var fields=new Dictionary<string,object?>();foreach(var f in obj.GetType().GetFields()) {object? val=f.GetValue(obj);if(val is byte[] raw)fields[f.Name]=new{bytes=raw.Length,hex=Convert.ToHexString(raw)};else if(val is IEnumerable en&&val is not string)fields[f.Name]=en.Cast<object>().ToArray();else fields[f.Name]=val?.ToString();}hirc.Add(fields);}
        banks.Add(new{path,index=(int)ex.UIndex,bytes=bytes.Length,sha256=Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(bytes)),bankId=(uint)parsed.ID,version=(uint)parsed.Version,media,hirc});
    }Save(Path.Combine(folder,"banks.json"),banks);Console.WriteLine("BANKS "+banks.Count);return;
}
if(args[0]=="index") {
    Save(args[2], ((IEnumerable)pk.Exports).Cast<dynamic>().Select(ex=>new{path=(string)ex.InstancedFullPath,cls=(string)ex.ClassName,index=(int)ex.UIndex,size=(int)ex.DataSize}).ToArray());return;
}
if(args[0]=="tables") {
    var tables=new List<object>();foreach(dynamic ex in pk.Exports) {
        if((string)ex.ClassName is not ("Bio2DA" or "Bio2DANumberedRows")||((string)ex.InstancedFullPath).StartsWith("Default__"))continue;
        dynamic table=Activator.CreateInstance(T("LegendaryExplorerCore.Unreal.Classes.Bio2DA"),new object[]{(object)ex})!;
        var rows=new List<object>();for(int r=0;r<(int)table.RowCount;r++) {var cells=new Dictionary<string,string?>();for(int c=0;c<(int)table.ColumnCount;c++){object? cell=table[r,c];cells[(string)table.ColumnNames[c]]=cell?.ToString();}rows.Add(new{row=(string)table.RowNames[r],cells});}
        tables.Add(new{path=(string)ex.InstancedFullPath,rows});
    } Save(args[2],tables);Console.WriteLine("TABLES "+tables.Count);return;
}
if(args[0]=="decompile") {
    Directory.CreateDirectory(args[2]);var options=Activator.CreateInstance(T("LegendaryExplorerCore.UnrealScript.UnrealScriptOptionsPackage"))!;
    var gamePath=Path.GetFullPath(Path.Combine(Path.GetDirectoryName(Path.GetFullPath(args[1]))!,"../.."));
    options.GetType().GetProperty("GamePathOverride")!.SetValue(options,gamePath);
    using var lib=(IDisposable)Activator.CreateInstance(T("LegendaryExplorerCore.UnrealScript.FileLib"),new object[]{(object)pk,false})!;
    if(!(bool)lib.GetType().GetMethod("Initialize")!.Invoke(lib,new object[]{options,false})!)throw new Exception("FileLib initialization failed");
    foreach(dynamic ex in pk.Exports) {
        if((string)ex.ClassName!="Class")continue;string name=ex.InstancedFullPath;if(!name.Contains(args[3],StringComparison.OrdinalIgnoreCase))continue;
        var result=T("LegendaryExplorerCore.UnrealScript.UnrealScriptCompiler").GetMethod("DecompileExport")!.Invoke(null,new object?[]{(object)ex,lib,options})!;
        var text=(string)result.GetType().GetField("Item2")!.GetValue(result)!;File.WriteAllText(Path.Combine(args[2],name+".uc"),text);Console.WriteLine("DECOMPILED "+name);
    }return;
}
if(args[0]=="scriptcheck") {
    var options=Activator.CreateInstance(T("LegendaryExplorerCore.UnrealScript.UnrealScriptOptionsPackage"))!;
    options.GetType().GetProperty("GamePathOverride")!.SetValue(options,Path.GetFullPath(Path.Combine(Path.GetDirectoryName(Path.GetFullPath(args[1]))!,"../..")));
    using var lib=(IDisposable)Activator.CreateInstance(T("LegendaryExplorerCore.UnrealScript.FileLib"),new object[]{(object)pk,false})!;
    if(!(bool)lib.GetType().GetMethod("Initialize")!.Invoke(lib,new object[]{options,false})!)throw new Exception("FileLib initialization failed");
    var beforeData=((IEnumerable)pk.Exports).Cast<dynamic>().ToDictionary(ex=>(string)ex.InstancedFullPath,ex=>(byte[])ex.Data);
    var before=beforeData.ToDictionary(kv=>kv.Key,kv=>Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(kv.Value)));
    var checks=new List<object>();var allowed=new HashSet<string>();foreach(var row in JsonDocument.Parse(File.ReadAllText(args[2])).RootElement.EnumerateArray()) {
        string target=row.GetProperty("target").GetString()!,source=row.GetProperty("source").GetString()!;dynamic ex=pk.FindExport(target);if(ex==null)throw new Exception("Missing export: "+target);
        allowed.Add(target);
        var result=T("LegendaryExplorerCore.UnrealScript.UnrealScriptCompiler").GetMethod("CompileFunction")!.Invoke(null,new object[]{(object)ex,File.ReadAllText(source),lib,options})!;
        var node=result.GetType().GetField("Item1")!.GetValue(result);var log=result.GetType().GetField("Item2")!.GetValue(result)!;
        bool errors=(bool)log.GetType().GetProperty("HasErrors")!.GetValue(log)!;
        checks.Add(new{target,source,errors,log=log.ToString()});if(node==null||errors){Save(args[3],checks);throw new Exception("Script compilation failed: "+log);}
    }
    var changed=((IEnumerable)pk.Exports).Cast<dynamic>().Where(ex=>!before.TryGetValue((string)ex.InstancedFullPath,out var hash)||hash!=Convert.ToHexString(System.Security.Cryptography.SHA256.HashData((byte[])ex.Data))).Select(ex=>(string)ex.InstancedFullPath).ToArray();
    var otherChanges=changed.Where(x=>!allowed.Contains(x)).Select(x=>new{path=x,before=Convert.ToHexString(beforeData[x]),after=Convert.ToHexString((byte[])pk.FindExport(x).Data)}).ToArray();
    var baselineFunctionHashes=allowed.ToDictionary(x=>x,x=>before[x]);Save(args[3],new{checks,changed,otherChanges,baselineFunctionHashes});if(otherChanges.Length>0)throw new Exception("Unexpected export changes");
    if(args.Length>4) {var target=Path.GetFullPath(args[4]);if(!target.StartsWith(Path.Combine(root,"work")+Path.DirectorySeparatorChar,StringComparison.OrdinalIgnoreCase))throw new Exception("Fixture must stay inside project work");Directory.CreateDirectory(Path.GetDirectoryName(target)!);Call(T("LegendaryExplorerCore.Packages.PackageSaver").GetMethod("Save")!,null,(object)pk,target);}
    Console.WriteLine("COMPILED_FUNCTIONS "+checks.Count);return;
}
object Read(object value) {
    dynamic v=value;var t=value.GetType();string name=v.Name.ToString();
    if(t.Name=="StructProperty")return new{name,type=t.Name,items=((IEnumerable)v.Properties).Cast<object>().Select(Read).ToArray()};
    if(t.Name.StartsWith("ArrayProperty"))return new{name,type=t.Name,items=((IEnumerable)v).Cast<object>().Select(Read).ToArray()};
    object? val=t.GetProperty("Value")?.GetValue(value);string? resolved=null;if(t.Name=="ObjectProperty"&&val is int id&&id!=0){dynamic en=pk.GetEntry(id);resolved=en?.InstancedFullPath;}
    return new{name,type=t.Name,value=val?.ToString(),resolved};
}
if(args[0]=="dump") {
    var rows=new List<object>();foreach(dynamic ex in pk.Exports) {
        string path=ex.InstancedFullPath,cls=ex.ClassName;if(args.Length>3&&!path.Contains(args[3],StringComparison.OrdinalIgnoreCase)&&!cls.Contains(args[3],StringComparison.OrdinalIgnoreCase))continue;
        rows.Add(new{path,cls,index=(int)ex.UIndex,size=(int)ex.DataSize,properties=((IEnumerable)ex.GetProperties()).Cast<object>().Select(Read).ToArray()});
    } Save(args[2],rows); Console.WriteLine("EXPORTS "+rows.Count);return;
}
throw new Exception("Unknown command: "+args[0]);
} catch (Exception error) {
    Console.Error.WriteLine(error);
    Environment.ExitCode = 1;
}
