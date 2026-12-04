param(
  [string]$Source = (Join-Path $PSScriptRoot "..\frontend\public\icon-512.png"),
  [string]$OutDir = (Join-Path $PSScriptRoot "..\extension\icons")
)
Add-Type -AssemblyName System.Drawing
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
$origen = [System.Drawing.Image]::FromFile((Resolve-Path $Source))
foreach ($tamano in 16, 32, 48, 128) {
  $bmp = [System.Drawing.Bitmap]::new($tamano, $tamano)
  $g = [System.Drawing.Graphics]::FromImage($bmp)
  $g.InterpolationMode = [System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic
  $g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::HighQuality
  $g.PixelOffsetMode = [System.Drawing.Drawing2D.PixelOffsetMode]::HighQuality
  $g.DrawImage($origen, 0, 0, $tamano, $tamano)
  $g.Dispose()
  $bmp.Save((Join-Path $OutDir ("icon-{0}.png" -f $tamano)), [System.Drawing.Imaging.ImageFormat]::Png)
  $bmp.Dispose()
}
$origen.Dispose()
Get-ChildItem $OutDir -Filter *.png | Sort-Object Name | Select-Object Name, Length