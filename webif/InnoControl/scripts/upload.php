<?php
/*******************************************************************************
 *                                  INFO
 *
 * Filename :    upload.php
 * Directory:    /var/www/InnoControl/scripts/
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
 *  This script is used for file uploading.
 *
 *                              URL-PARAMETER
 *  settings_upload: innotune settings upload
 *  music_upload   : mpd music file upload
 *  certs_upload   : vpn certificate upload
 *
 ******************************************************************************/
 
function restoreResult($raw, $code, $message) {
    if ($raw) {
        http_response_code($code);
        header('Content-Type: text/plain; charset=UTF-8');
        exit($message);
    }
    header('Location: /#docs?result=' . rawurlencode($message), true, 303);
    exit;
}

if (isset($_GET['settings_upload']) || isset($_POST['settings_upload'])) {
    $raw = isset($_SERVER['CONTENT_TYPE']) && strtolower(trim($_SERVER['CONTENT_TYPE'])) === 'application/zip';
    $limit = 128 * 1024 * 1024;
    session_start();
    $loggedIn = !empty($_SESSION['logged_in']);
    session_write_close();
    if (!$loggedIn) restoreResult($raw, 403, 'Bitte zuerst in InnoControl anmelden.');
    if ($_SERVER['REQUEST_METHOD'] !== 'POST') restoreResult($raw, 405, 'Zum Wiederherstellen eine Sicherung hochladen.');

    if ($raw) {
        $declared = isset($_SERVER['CONTENT_LENGTH']) ? (int) $_SERVER['CONTENT_LENGTH'] : null;
        if ($declared !== null && $declared > $limit) restoreResult(true, 413, 'Die Sicherung ist größer als 128 MiB.');
        $body = fopen('php://input', 'rb');
        $input = tmpfile();
        if (!$body || !$input) restoreResult(true, 500, 'Der Upload konnte nicht zwischengespeichert werden.');
        $size = stream_copy_to_stream($body, $input, $limit + 1);
        fclose($body);
        if ($size > $limit) restoreResult(true, 413, 'Die Sicherung ist größer als 128 MiB.');
        if ($size === false || $size === 0 || ($declared !== null && $size !== $declared) || !rewind($input)) {
            restoreResult(true, 400, 'Der Upload ist unvollständig.');
        }
    } else {
        $file = isset($_FILES['userfile']) ? $_FILES['userfile'] : null;
        if (!$file || $file['error'] !== UPLOAD_ERR_OK || $file['name'] !== 'settings.zip'
            || !is_uploaded_file($file['tmp_name'])) {
            restoreResult(false, 400, 'Upload fehlgeschlagen. Bitte settings.zip erneut auswählen.');
        }
        if ($file['size'] > $limit) restoreResult(false, 413, 'Die Sicherung ist größer als 128 MiB.');
        $input = fopen($file['tmp_name'], 'rb');
        if (!$input) restoreResult(false, 500, 'Die hochgeladene Sicherung ist nicht lesbar.');
    }

    $descriptors = array(0 => $input, 1 => array('file', '/dev/null', 'w'),
                         2 => array('file', 'php://stderr', 'w'));
    $process = proc_open('/usr/bin/sudo -n /var/www/sudoscript.sh restore_settings', $descriptors, $pipes);
    $ok = is_resource($process) && proc_close($process) === 0;
    fclose($input);
    if (!$ok) restoreResult($raw, 422, 'Wiederherstellung fehlgeschlagen. Archiv und freien Speicher prüfen.');
    restoreResult($raw, 200, 'Sicherung wiederhergestellt. Bitte die Audio-Konfiguration neu erzeugen und den Server neu starten.');
}

if (isset($_POST['music_upload'])){
    $uploaddir = '/media/Soundfiles/uploads/';
    $uploadfile = $uploaddir . basename($_FILES['userfile']['name']);

    if (move_uploaded_file($_FILES['userfile']['tmp_name'], $uploadfile)) {
        $CONTROL_INPUT="erfolgreich";
    } else {
        $CONTROL_INPUT="fehlgeschlagen!";
        echo $uploadfile;
    }
    header('Location: http://'.$_SERVER['SERVER_ADDR'].'/#mpd?result='.$CONTROL_INPUT);
}

if (isset($_POST['certs_upload'])) {
    $uploaddir = '/var/www/upload_download/';
    $uploadfile = $uploaddir . basename($_FILES['userfile']['name']);
    if (move_uploaded_file($_FILES['userfile']['tmp_name'], $uploadfile)) {
        exec("sudo /var/www/sudoscript.sh vpn_certs");
        $CONTROL_INPUT="erfolgreich";
    } else {
        $CONTROL_INPUT="fehlgeschlagen!";
        echo $uploadfile;
    }
    header('Location: http://'.$_SERVER['SERVER_ADDR'].'/#settings?result='.$CONTROL_INPUT);
}

echo $CONTROL_INPUT;
?>
