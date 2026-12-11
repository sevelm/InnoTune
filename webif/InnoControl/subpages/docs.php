<?php
/**
 * Created by PhpStorm.
 * User: Julian
 * Date: 11.08.2016
 * Time: 16:15
 */

// Verfügbare Version einlesen
$datei = "https://raw.githubusercontent.com/sevelm/InnoTune/master/version.txt"; // Name der Datei
$version_server = file($datei); // Datei in ein Array einlesen
//Aktuelle Version einlesen
$datei = "/var/www/version.txt"; // Name der Datei
$version_local = file($datei); // Datei in ein Array einlesen

$kernel_datei = "/var/www/kernel/version.txt";
$kernel = file($kernel_datei);
$kernel_local = exec("uname -r");
?>

<div class="demo-card-wide mdl-card mdl-shadow--2dp mdl-cell mdl-cell--12-col">
    <div class="mdl-card__title">
        <h2 class="mdl-card__title-text">Download Loxone Vorlagen</h2>
    </div>
    <div class="mdl-card__supporting-text">
        <div class="mdl-grid">
            <h5 class="mdl-cell mdl-cell--5-col">Loxone Musterprojekt Downloaden</h5>
            <a style="border-radius: 0;" href="http://www.innotune.at/download" target="_blank"
               class="mdl-button mdl-button--primary mdl-button--icon mdl-js-button mdl-js-ripple-effect mdl-cell mdl-cell--2-col">Download</a>
        </div>
        <div class="mdl-grid">
            <h5 class="mdl-cell mdl-cell--5-col">Virtuelle Ausgänge</h5>
            <a style="border-radius: 0;" href="http://www.innotune.at/download" target="_blank"
               class="mdl-button mdl-button--primary mdl-button--icon mdl-js-button mdl-js-ripple-effect mdl-cell mdl-cell--2-col">Download</a>
        </div>
        <div class="mdl-grid">
            <h5 class="mdl-cell mdl-cell--5-col">InnoTune-Loxone Integrator</h5>
            <a style="border-radius: 0;" href="http://www.innotune.at/download" target="_blank"
               class="mdl-button mdl-button--primary mdl-button--icon mdl-js-button mdl-js-ripple-effect mdl-cell mdl-cell--2-col">Download</a>
        </div>
    </div>
</div>
<div class="demo-card-wide mdl-card mdl-shadow--2dp mdl-cell mdl-cell--6-col">
    <div class="mdl-card__title">
        <h2 class="mdl-card__title-text">Update</h2>
    </div>
    <div class="mdl-card__supporting-text">
        <div class="mdl-grid">
            <div class="mdl-cell mdl-cell--12-col">
                <br>
                <div class="mdl-grid">
                    <h5 class="mdl-cell mdl-cell--7-col">Aktuelle Version</h5>
                    <p><?php echo $version_local[0]; ?></p>
                </div>
                <div class="mdl-grid">
                    <h5 class="mdl-cell mdl-cell--7-col">Verfügbare Version</h5>
                    <?php if (strcmp ("", trim($version_server[0])) == 0) { ?>
                        <p><?php echo "Konnte nicht geladen werden!"; ?></p>
                    <?php } else { ?>
                        <p><?php echo $version_server[0]; ?></p>
                    <?php } ?>
                </div>
                <br>
                <?php
                  if (strpos($kernel_local, 'rockchip') !== false) {
                 ?>
                  <div class="mdl-grid">
                      <h5 class="mdl-cell mdl-cell--7-col">Aktuelle Kernelversion</h5>
                      <p><?php echo $kernel_local; ?></p>
                  </div>
                  <div class="mdl-grid">
                      <h5 class="mdl-cell mdl-cell--7-col">Verfügbare Kernelversion</h5>
                      <p><?php echo $kernel[0]; ?></p>
                  </div>
                <?php }?>
            </div>
        </div>
    </div>
    <div class="mdl-card__actions mdl-card--border">
    <?php
    if (strcmp ("", trim($version_server[0])) == 0) {
        echo "<button disabled='' class=\"mdl-button mdl-button--colored mdl-js-button mdl-js-ripple-effect\" >
            UPDATE
        </button >";
    } else {
        if (strcmp(trim($version_local[0]), trim($version_server[0])) == 0) {
            echo "<button disabled='' class=\"mdl-button mdl-button--colored mdl-js-button mdl-js-ripple-effect\" >
                UPDATE
            </button >";
        } else {
            echo "<button ng-disabled='internetLost' ng-click='update()' class=\"mdl-button mdl-button--colored mdl-js-button mdl-js-ripple-effect\" >
                UPDATE
            </button >";
        }
    }
    if (strpos($kernel_local, 'rockchip') !== false) {
      if (strcmp(trim($kernel_local), trim($kernel[0])) == 0) {
          echo "<button disabled='' class=\"mdl-button mdl-button--colored mdl-js-button mdl-js-ripple-effect\" >
              KERNEL-UPDATE
          </button >";
      } else {
          echo "<button ng-click='updateKernel()' class=\"mdl-button mdl-button--colored mdl-js-button mdl-js-ripple-effect\" >
              KERNEL-UPDATE
          </button >";
      }
    }
    ?>
  </div>
</div>

<div class="mdl-cell mdl-cell--6-col" style="margin: 0">
  <div class="demo-card-wide mdl-card mdl-shadow--2dp mdl-cell mdl-cell--12-col">
      <div class="mdl-card__title">
          <h2 class="mdl-card__title-text">Sicherung exportieren</h2>
      </div>
      <div class="mdl-card__supporting-text">
          <h5>Einstellungen und MPD-Playlists auf dem PC sichern</h5>
          <br>
      </div>
      <div class="mdl-card__actions mdl-card--border">
          <a href="/scripts/download.php?file=settings"
             class="mdl-button mdl-button--colored mdl-js-button mdl-js-ripple-effect">
              Sichern
          </a>
      </div>
      <div class="mdl-card__menu">
          <button class="mdl-button mdl-button--icon mdl-js-button mdl-js-ripple-effect">
              <i class="material-icons">info</i>
              <md-tooltip md-direction="bottom">
                  Die Sicherung enthält Playlist-Namen, Lautstärken, MPD-Titellisten<br>
                  und die darin verwendeten lokalen Audiodateien.<br><br>
                  Des Weiteren benötigen Sie das Backup für den Loxone-Integrator.
              </md-tooltip>
          </button>
      </div>
  </div>
  <div ng-init="isfileuploaded()" class="demo-card-wide mdl-card mdl-shadow--2dp mdl-cell mdl-cell--12-col">
      <div class="mdl-card__title">
          <h2 class="mdl-card__title-text">Sicherung importieren</h2>
      </div>
      <div class="mdl-card__supporting-text">
          <h5>InnoTune-Sicherung wiederherstellen</h5>
          Die Sicherung ersetzt die Einstellungen, auch für das Netzwerk. Bei neuen Sicherungen ersetzt sie zusätzlich die gespeicherten MPD-Playlists.<br><br>
          Datei <b>settings.zip</b> auswählen (maximal 128 MiB).
          <br/>
          <br>
          <div class="mdl-card__actions mdl-card--border">
              <form enctype="multipart/form-data" action="scripts/upload.php?settings_upload" method="POST">
                  <label class="mdl-button">
                      <input name="userfile" id="settings-file" type="file" accept=".zip,application/zip" ng-click="settingsupload=1"/>
                      Settings importieren
                  </label>
                  <span class="settings-filename"></span>
                  <button id="settings_upload" type="submit" disabled name="settings_upload" value="Wiederherstellen"
                          class="mdl-button mdl-button--colored mdl-js-button mdl-js-ripple-effect">Wiederherstellen
                  </button>
                  <p id="restore-status" role="status" aria-live="polite"></p>

              </form>
          </div>
      </div>
      <div class="mdl-card__menu">
          <button class="mdl-button mdl-button--icon mdl-js-button mdl-js-ripple-effect">
              <i class="material-icons">info</i>
              <md-tooltip md-direction="bottom">
                  Hier können Sie ein gespeichertes Backup wieder in den Server einspielen.<br>
                  Danach muss die Audio-Konfiguration neu erzeugt und ein Reboot durchgeführt werden.
              </md-tooltip>
          </button>
      </div>
  </div>
</div>

<div class="demo-card-wide mdl-card mdl-shadow--2dp mdl-cell mdl-cell--6-col">
    <div class="mdl-card__title">
        <h2 class="mdl-card__title-text">Log</h2>
    </div>
    <div class="mdl-card__supporting-text">
      <div class="mdl-grid">
          <div class="mdl-cell mdl-cell--12-col">
              <h5 style="margin-top: 0">Letzten Einträge:</h5>
              <p>
                <?php
                    $out = array();
                    exec("tail -5 /var/www/checkprocesses.log", $out);
                    foreach($out as $line) {
                      echo "$line<br>";
                    }
                ?>
              </p>
          </div>
      </div>
    </div>
    <div class="mdl-card__menu">
        <button class="mdl-button mdl-button--icon mdl-js-button mdl-js-ripple-effect">
            <i class="material-icons">info</i>
            <md-tooltip md-direction="bottom">
                Hier sehen Sie die Logs des Servers.<br>
                Weitere Infos finden Sie auch unter "Meldungen".
            </md-tooltip>
        </button>
    </div>
    <div class="mdl-card__actions mdl-card--border">
        <a href="/api/helper.php?logfile"
           class="mdl-button mdl-button--colored mdl-js-button mdl-js-ripple-effect">
            Sichern
        </a>
        <a href="/log/"
           class="mdl-button mdl-button--colored mdl-js-button mdl-js-ripple-effect">
            Weitere Logs
        </a>
        <button ng-click="resetLogs($event)"
                class="mdl-button mdl-button--colored mdl-js-button mdl-js-ripple-effect"
                style="color: rgb(255, 54, 47);">
            Logs löschen
        </button>
    </div>
</div>

<div class="demo-card-wide mdl-card mdl-shadow--2dp mdl-cell mdl-cell--6-col">
    <div class="mdl-card__title">
        <h2 class="mdl-card__title-text">Changelog</h2>
    </div>
    <div class="mdl-card__supporting-text">
      <div class="mdl-grid">
          <div class="mdl-cell mdl-cell--12-col">
                <h5 style="margin-top: 0">Changelog:</h5>
                <ul>
                <?php
                    echo shell_exec("cd /opt/innotune/update/cache/InnoTune ; git log --date=short --pretty=format:'<li> <a href=\"http://github.com/sevelm/InnoTune/commit/%H\"> view commit &bull;</a> %x09%ad: %s</li> ' | head -n 5");
                ?>
                </ul>
          </div>
      </div>
    </div>
    <div class="mdl-card__menu">
        <button class="mdl-button mdl-button--icon mdl-js-button mdl-js-ripple-effect">
            <i class="material-icons">info</i>
            <md-tooltip md-direction="bottom">
                Zeigt die Änderungen der letzten Updates.
            </md-tooltip>
        </button>
    </div>
</div>

<script type="application/javascript">
    Array.prototype.forEach.call(document.querySelectorAll('form[action*="?settings_upload"]'), function (form) {
        var picker = form.elements.userfile;
        var button = form.querySelector('button[type="submit"]');
        var status = form.querySelector('[role="status"]');
        picker.onchange = function () {
            var file = picker.files[0];
            form.querySelector('.settings-filename').textContent = file ? file.name : '';
            button.disabled = !file || file.name !== 'settings.zip' || file.size > 128 * 1024 * 1024;
            status.textContent = file && button.disabled ? 'Bitte eine settings.zip bis 128 MiB auswählen.' : '';
        };
        form.onsubmit = function (event) {
            event.preventDefault();
            if (button.disabled) return;
            var file = picker.files[0];
            var request = new XMLHttpRequest();
            request.open('POST', form.action);
            request.setRequestHeader('Content-Type', 'application/zip');
            button.disabled = true;
            picker.disabled = true;
            status.textContent = 'Sicherung wird übertragen und wiederhergestellt …';
            request.onload = function () {
                var isText = (request.getResponseHeader('Content-Type') || '').indexOf('text/plain') === 0;
                status.textContent = isText ? request.responseText : 'Unerwartete Antwort des Servers. Bitte Anmeldung und Sicherung prüfen.';
                if (!isText || request.status !== 200) button.disabled = false;
                picker.disabled = false;
            };
            request.onerror = function () {
                status.textContent = 'Verbindung unterbrochen. Bitte den Stand auf dem Server prüfen.';
                picker.disabled = false;
                button.disabled = false;
            };
            request.send(file);
        };
    });
</script>
