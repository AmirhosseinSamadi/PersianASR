param([string]$Screen = '01-workspace-1440x900.png', [string]$Output = 'reference-comparison.png',
      [string]$PreviousScreen, [string]$LeftLabel = 'Craft  /  supplied reference',
      [string]$RightLabel = 'PersianASR  /  Canvas Edition')
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
$root = Split-Path $PSScriptRoot -Parent
$left = if ($PreviousScreen) { Join-Path $root "screenshots/$PreviousScreen" } else { Join-Path $PSScriptRoot 'craft-reference.jpg' }
$reference = [Drawing.Image]::FromFile($left)
$render = [Drawing.Image]::FromFile((Join-Path $root "screenshots/$Screen"))
$gap = 18
$top = 46
$board = [Drawing.Bitmap]::new(($reference.Width + $render.Width + 3*$gap), ([Math]::Max($reference.Height,$render.Height)+$top+$gap))
$g = [Drawing.Graphics]::FromImage($board)
$font = [Drawing.Font]::new('Segoe UI',14)
try {
  $g.Clear([Drawing.Color]::FromArgb(242,242,236))
  $g.DrawString($LeftLabel, $font, [Drawing.Brushes]::Black,$gap,9)
  $g.DrawString($RightLabel, $font, [Drawing.Brushes]::Black,($reference.Width+2*$gap),9)
  $g.DrawImageUnscaled($reference,$gap,$top)
  $g.DrawImageUnscaled($render,($reference.Width+2*$gap),$top)
  $board.Save((Join-Path $root "screenshots/$Output"),[Drawing.Imaging.ImageFormat]::Png)
} finally {
  $font.Dispose()
  $g.Dispose()
  $board.Dispose()
  $render.Dispose()
  $reference.Dispose()
}

