param(
    [Parameter(Mandatory)][string]$EditorPath,
    [Parameter(Mandatory)][string]$InputDirectory,
    [Parameter(Mandatory)][string]$OutputDirectory
)

$ErrorActionPreference = 'Stop'
$EditorPath = (Resolve-Path -LiteralPath $EditorPath).Path
$InputDirectory = (Resolve-Path -LiteralPath $InputDirectory).Path
$OutputDirectory = (Resolve-Path -LiteralPath $OutputDirectory).Path
$env:Path = "$EditorPath;$env:Path"
$assembly = [Reflection.Assembly]::LoadFrom((Join-Path $EditorPath 'Firaxis.CivTech.Impl.dll'))
$type = $assembly.GetType('Firaxis.CivTech.Autodesk_FBXInterface', $true)
$wrapper = $type.GetMethod('ExportGeometry')

# SDK 2.9.29 calls this converter after obtaining a visible editor window.
$call = $wrapper.GetMethodBody().GetILAsByteArray()
$export = $wrapper.Module.ResolveMethod([BitConverter]::ToInt32($call, 38))
if ($export.Name -ne 'ExportFBXScene' -or $export.GetParameters().Count -ne 6) {
    throw 'Unexpected SDK FBX converter signature.'
}

$importer = [Activator]::CreateInstance($type)
try {
    foreach ($model in @('SUOLIN_GREAT_TREE', 'SORIN_Construction')) {
        $fbx = Join-Path $InputDirectory "$model.fbx"
        $nodes = @($importer.GetRootModels($fbx))
        if (!$nodes.Count) { throw "No mesh roots found in $fbx" }
        foreach ($node in $nodes) {
            $stem = $node -replace '^SUOLIN', 'SORIN'
            $fgx = Join-Path $OutputDirectory "$stem.fgx"
            $parameters = [object[]]@($fbx.PSObject.BaseObject, $node.PSObject.BaseObject,
                $fgx.PSObject.BaseObject, $false, $false, [IntPtr]::Zero)
            if (!$export.Invoke($null, $parameters)) { throw "SDK export failed for $node" }
        }
    }
} finally {
    $importer.Dispose()
}
