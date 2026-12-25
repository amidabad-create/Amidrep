# server_result_fa.ps1
# نمایش نتیجه نصب راه‌اندازی خودکار سرور دبیرخانه در قالب یک کادر پیام فارسی
# فراخوانی از install_server_autostart_windows.bat:
#   powershell -NoProfile -ExecutionPolicy Bypass -File server_result_fa.ps1 -Result success -Py "C:\..."
param(
    [Parameter(Mandatory = $true)][string]$Result,
    [string]$Py = ''
)

$ErrorActionPreference = 'SilentlyContinue'
try { Add-Type -AssemblyName System.Windows.Forms | Out-Null } catch { exit }

$title = 'راه‌اندازی خودکار سرور دبیرخانه'

$msgs = @{}

$msgs['success'] = @'
انجام شد.
سرور دبیرخانه اکنون اجرا است و از این به بعد با هر بار روشن شدن کامپیوتر به‌صورت خودکار بالا می‌آید.

برای بررسی، در مرورگر همین کامپیوتر آدرس http://localhost:8080 را باز کنید.
سایر کامپیوترهای شبکه نیز به آدرس http://IP-این-کامپیوتر:8080 وصل می‌شوند.
'@

$msgs['noadmin'] = @'
این فایل باید با دسترسی Administrator اجرا شود.
روی فایل install_server_autostart_windows.bat راست‌کلیک کنید و Run as administrator را انتخاب کنید.
'@

$msgs['nopython'] = @'
پایتون قابل اجرا در این کامپیوتر پیدا نشد.
اگر پوشه برنامه را از کامپیوتر دیگری کپی کرده‌اید، پایتون همراه آن در این کامپیوتر کار نمی‌کند.
راه‌حل: فایل install_windows.bat را روی همین کامپیوتر اجرا کنید تا پایتون و کتابخانه‌ها نصب شوند.
'@

$msgs['nolibs'] = @'
کتابخانه openpyxl پیدا نشد و نصب خودکار آن هم ناموفق بود (احتمالاً اینترنت وصل نیست).
اگر اینترنت دارید، فایل install_windows.bat را اجرا کنید.
اگر اینترنت ندارید، از یک کامپیوتر متصل به اینترنت بسته openpyxl را دانلود کنید و به‌صورت آفلاین روی همین کامپیوتر نصب کنید.
'@

$msgs['writefail'] = @'
نوشتن فایل python_path.txt ممکن نشد؛ درایو محل برنامه احتمالاً فقط‌خواندنی، پرشده یا خراب است.
پیشنهاد: پوشه برنامه را روی درایو محلی (مثل C:\Dabirkhane) کپی کنید و دوباره فایل نصب را اجرا کنید.
'@

$msgs['taskfail'] = @'
ساخت تسک زمان‌بندی‌شده DabirkhaneServer ناموفق بود.
متن خطا در پنجره سیاه (cmd) نمایش داده شده است؛ آن را یادداشت کنید و در گزارش خرابی درج کنید.
'@

$msgs['runfail'] = @'
تسک ساخته شد ولی اجرای اولیه آن ناموفق بود.
کامپیوتر را یک بار ری‌استارت کنید، یا فایل run_server_windows.bat را دستی اجرا کنید و پیام آن را بررسی کنید.
'@

$msgs['unknown'] = @'
وضعیت نصب نامشخص است. جزئیات در پنجره سیاه (cmd) دیده می‌شود.
'@

if ($msgs.ContainsKey($Result)) { $msg = $msgs[$Result] } else { $msg = $msgs['unknown'] + "`nResult: " + $Result }
if ($Py -ne '') { $msg = $msg + "`n`nPython: " + $Py }

$isError = ($Result -ne 'success')
$icon = [System.Windows.Forms.MessageBoxIcon]::Warning
if (-not $isError) { $icon = [System.Windows.Forms.MessageBoxIcon]::Information }

try {
    [System.Windows.Forms.MessageBox]::Show($msg, $title,
        [System.Windows.Forms.MessageBoxButtons]::OK, $icon,
        [System.Windows.Forms.MessageBoxDefaultButton]::Button1,
        [System.Windows.Forms.MessageBoxOptions]::RtlReading) | Out-Null
} catch {
    [System.Windows.Forms.MessageBox]::Show($msg, $title) | Out-Null
}
