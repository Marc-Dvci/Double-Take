# Run from the repository root. Files in build/vm come from qnx/image.sh.
param([string]$Qemu = "qemu-system-x86_64.exe", [int]$Port = 2262, [string]$Directory = "build/vm")
$ErrorActionPreference = 'Stop'
if ($Port -lt 1024 -or $Port -gt 65535) { throw 'Choose a TCP port from 1024 to 65535.' }
$dir = (Resolve-Path -LiteralPath $Directory).Path
foreach ($file in 'ifs.bin','disk-qemu','disk-qemu.vmdk') {
    if (-not (Test-Path -LiteralPath (Join-Path $dir $file))) { throw "Missing $file" }
}
$cpu = 'host,+arat,x-force-features=on,-avx512f,-avx512dq,-avx512ifma,-avx512cd,-avx512bw,-avx512vl,-avx512vbmi,-avx512vbmi2,-avx512vnni,-avx512bitalg,-avx512-vpopcntdq,-avx512-bf16'
$options = @('-accel','whpx','-machine','pc','-cpu',$cpu,'-smp','2','-m','2G',
    '-snapshot','-drive','file=disk-qemu.vmdk,if=ide,id=drv0',
    '-netdev',"user,id=net0,restrict=on,hostfwd=tcp:127.0.0.1:$Port-:22",
    '-device','virtio-net-pci,netdev=net0','-object','rng-builtin,id=rng0',
    '-device','virtio-rng-pci,rng=rng0','-kernel','ifs.bin','-display','none','-vga','none',
    '-serial',"file:console-$Port.log",'-pidfile',"qemu-$Port.pid")
Start-Process -FilePath $Qemu -ArgumentList $options -WorkingDirectory $dir -WindowStyle Hidden -PassThru `
    -RedirectStandardError (Join-Path $dir "qemu-$Port.err") -RedirectStandardOutput (Join-Path $dir "qemu-$Port.out")
