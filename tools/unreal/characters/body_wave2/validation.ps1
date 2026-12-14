# Assemble the matched Blender renders without changing geometry, exposure or framing.
param([string]$Suffix = '')
Add-Type -AssemblyName System.Drawing
$folder = (Resolve-Path "$PSScriptRoot/../../../../library/gated/characters/body_wave2/grey").Path
function Write-ZombieViews([string]$file, [string[]]$angles, [string[]]$titles) {
    $columns = $angles.Count
    $width = 640
    $height = 704
    $sheet = [Drawing.Bitmap]::new(($columns*($width+6)+6),($height*2+134))
    $context = [Drawing.Graphics]::FromImage($sheet)
    $heading = [Drawing.Font]::new('Segoe UI',16,[Drawing.FontStyle]::Bold)
    $caption = [Drawing.Font]::new('Segoe UI',14)
    try {
        $context.Clear([Drawing.Color]::FromArgb(22,23,25))
        $context.TextRenderingHint = 'AntiAliasGridFit'
        $context.InterpolationMode = 'HighQualityBicubic'
        for($c=0;$c -lt $columns;$c++){
            $x=6+$c*($width+6)
            $context.DrawString($titles[$c],$heading,[Drawing.Brushes]::White,($x+14),12)
            $r=0
            foreach ($state in 'closed','scream'){
                $y = 54+$r*($height+40)
                $image = [Drawing.Image]::FromFile((Join-Path $folder "ZombieGrey_LOD0${Suffix}_$($angles[$c])_${state}.png"))
                try {
                    if ($image.Width -lt 600) {throw 'Run the final validate renders first.'}
                    $context.DrawImage($image,$x,$y,$width,$height)
                } finally {$image.Dispose()}
                $context.DrawString($state.ToUpper(),$caption,[Drawing.Brushes]::LightGray,($x+14),($y+$height+5))
                $r++
            }
        }
        $sheet.Save((Join-Path $folder "$file$Suffix.png"),[Drawing.Imaging.ImageFormat]::Png)
    } finally {$context.Dispose();$heading.Dispose();$caption.Dispose();$sheet.Dispose()}
}
Write-ZombieViews 'Anatomy' @('front','side','iso') @('Front','Profile  /  90°','Isometric  /  45° yaw, 35.3° elevation')
Write-ZombieViews 'Posture' @('quarter','posed','lateral') @('Three-quarter','Hunched  /  three-quarter','Hunched  /  profile')
