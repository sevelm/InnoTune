<?php
/*******************************************************************************
 *                                  INFO
 *
 * Filename :    download.php
 * Directory:    /var/www/InnoControl/api/
 * Created  :    24.07.2017 (initial git commit)
 * Edited   :    29.07.2020
 * Company  :    InnoTune elektrotechnik Severin Elmecker
 * Email    :    office@innotune.at
 * Website  :    https://innotune.at/
 * Git      :    https://github.com/sevelm/InnoTune/
 * Authors  :    Alexander Elmecker
 *               Julian Hoerbst
 *
 *                              DESCRIPTION
 *
 *  This script is used to download a certain file.
 *
 *                              URL-PARAMETER
 *  file: name of the requested file
 *
 ******************************************************************************/
function downloadError($code, $message) {
    http_response_code($code);
    header('Content-Type: text/plain; charset=UTF-8');
    exit($message);
}

$file = isset($_GET['file']) ? $_GET['file'] : '';
if ($file === 'settings') {
    session_start();
    $loggedIn = !empty($_SESSION['logged_in']);
    session_write_close();
    if (!$loggedIn) downloadError(403, 'Bitte zuerst in InnoControl anmelden.');

    $stream = tmpfile();
    if (!$stream) downloadError(500, 'Kein Speicherplatz für die Sicherung verfügbar.');
    // Send download headers only after the exporter has finished the complete ZIP.
    $descriptors = array(0 => array('file', '/dev/null', 'r'), 1 => $stream,
                         2 => array('file', 'php://stderr', 'w'));
    $process = proc_open('/usr/bin/sudo -n /var/www/sudoscript.sh store_settings', $descriptors, $pipes);
    if (!is_resource($process) || proc_close($process) !== 0 || !rewind($stream)) {
        downloadError(500, 'Die Sicherung konnte nicht erstellt werden.');
    }
    $name = 'settings.zip';
    $type = 'application/zip';
} else {
    $downloads = array(
        'loxone' => array('InnoTune.Loxone', 'application/loxone'),
        'virtuelle_ausgaenge' => array('innotune_vorlage_virtuelle_ausgaenge.zip', 'application/zip')
    );
    if (!is_string($file) || !isset($downloads[$file])) downloadError(404, 'Download nicht gefunden.');
    list($name, $type) = $downloads[$file];
    $stream = fopen(__DIR__ . '/../download/' . $name, 'rb');
    if (!$stream) downloadError(404, 'Download nicht gefunden.');
}

$stat = fstat($stream);
if (!$stat || $stat['size'] <= 0) downloadError(500, 'Die Download-Datei ist leer.');
header('Content-Type: ' . $type);
header('Content-Disposition: attachment; filename="' . $name . '"');
header('Content-Length: ' . $stat['size']);
header('Cache-Control: private, no-store');
fpassthru($stream);
fclose($stream);
