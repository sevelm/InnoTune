#!/bin/bash

################################################################################
################################################################################
##                                                                            ##
##                                generic.sh                                  ##
##                                                                            ##
## Directory:   /var/www/update/                                              ##
## Created  :   21.03.2019                                                    ##
## Edited   :   21.05.2026                                                    ##
## Company  :   InnoTune elektrotechnik Severin Elmecker                      ##
## Email    :   office@innotune.at                                            ##
## Website  :   https://innotune.at/                                          ##
## Git      :   https://github.com/sevelm/InnoTune/                           ##
## Authors  :   Alexander Elmecker                                            ##
##                                                                            ##
################################################################################
##                                                                            ##
##                                Description                                 ##
##                                                                            ##
## This script clears the update cache and clones the new software from the   ##
## github repository. Executes the newly downloaded update script to          ##
## continue the update-chain.                                                 ##
##                                                                            ##
##                                 References                                 ##
## /opt/innotune/update/cache/InnoTune/update.sh                              ##
## /var/www/update/full.sh                                                    ##
## /var/www/update/latest.sh                                                  ##
##                                                                            ##
################################################################################
################################################################################

# Stage all backup files from one commit before publishing any of them. On the
# one known upgrade path, leave existing packages, services and fan settings alone.
install_backup_files() (
    set -e
    checkout=/opt/innotune/update/cache/InnoTune
    helperdir=/usr/local/lib/innotune
    gitcmd=(/usr/bin/git --no-replace-objects -c "safe.directory=$checkout" -C "$checkout")
    revision=${2:-}
    if [[ -z "$revision" ]]; then revision=$("${gitcmd[@]}" rev-parse --verify 'HEAD^{commit}'); fi
    [[ "$revision" =~ ^[0-9a-f]{40}$ ]]
    sources=(innotune_backup.py)
    targets=("$helperdir/innotune_backup.py")
    if [[ "$1" == --backup-only ]]; then
        for path in InnoControl/scripts/download.php InnoControl/scripts/upload.php InnoControl/subpages/docs.php sudoscript.sh version.txt; do
            sources+=("webif/$path")
            targets+=("/var/www/$path")
        done
    fi

    install -d -o root -g root -m 0755 "$helperdir"
    stage=$(mktemp -d "$helperdir/.backup.XXXXXXXX")
    published=0
    cleanup() {
        local status=$? i
        trap - EXIT HUP INT TERM
        if (( status != 0 )); then
            for ((i=published-1; i>=0; i--)); do
                if [[ -f "$stage/old$i" ]]; then
                    mv -fT -- "$stage/old$i" "${targets[i]}" || exit 1
                else
                    rm -f -- "${targets[i]}" || exit 1
                fi
            done
        fi
        rm -rf -- "$stage"
        exit "$status"
    }
    trap cleanup EXIT
    trap 'exit 1' HUP INT TERM

    for i in "${!sources[@]}"; do
        file=$stage/new$i
        target=${targets[i]}
        blob=$("${gitcmd[@]}" rev-parse --verify "$revision:${sources[i]}")
        [[ "$blob" =~ ^[0-9a-f]{40}$ ]]
        "${gitcmd[@]}" cat-file blob "$blob" > "$file"
        [[ "$(/usr/bin/git hash-object --no-filters "$file")" == "$blob" ]]
        # rename() must be atomic, including when restoring an earlier file.
        [[ "$(stat -c %d "$stage")" == "$(stat -c %d "$(dirname "$target")")" ]]
        if [[ -e "$target" || -L "$target" ]]; then
            [[ -f "$target" && ! -L "$target" ]]
            cp -p -- "$target" "$stage/old$i"
        fi
        case "${sources[i]}" in
            innotune_backup.py) chmod 0644 "$file" ;;
            webif/sudoscript.sh) chmod 0755 "$file" ;;
            *)
                chown --reference="$target" "$file"
                chmod 0644 "$file" ;;
        esac
        if [[ "${sources[i]}" == webif/version.txt ]]; then
            [[ "$(cat "$file")" == 'V.2026.12.11-004' ]]
        fi
    done
    for i in "${!targets[@]}"; do
        published=$((i + 1))
        mv -fT -- "$stage/new$i" "${targets[i]}"
    done
)
install_backup_files "$@"
if [[ $? -ne 0 ]]; then
    echo "Fehler beim Installieren der Sicherungsfunktion" | tee /opt/innotune/settings/updatestatus.txt >&2
    exit 74
fi
if [[ "$1" == --backup-only ]]; then
    echo "100% - Sicherungsfunktion aktualisiert" > /opt/innotune/settings/updatestatus.txt
    exit 0
fi

echo "running generic update"
echo "10% - starting generic update" > /opt/innotune/settings/updatestatus.txt

# kill running audio processes to avoid conflicts
killall shairport
killall shairport-sync
killall squeezelite-armv6hf
killall squeezeboxserver
killall mpd
killall aplay
killall librespot
killall playmonitor

# fix dpkg errors if there are any
sudo DEBIAN_FRONTEND=noninteractive dpkg --configure -a --force-confdef --force-confold
sudo DEBIAN_FRONTEND=noninteractive apt-get -f -y install -o Dpkg::Options::="--force-confdef" -o Dpkg::Options::="--force-confold"

# update packages
sudo apt-get -y update
echo "20% - updated packages" > /opt/innotune/settings/updatestatus.txt

# copy settings directory and set permissions
cp -R /opt/innotune/update/cache/InnoTune/settings/* -n /opt/innotune/settings
sudo mkdir /opt/innotune/settings/settings_player/eq
sudo chmod -R 777 /opt/innotune/settings

# copy webinterface directory and set permissions
cp -R /opt/innotune/update/cache/InnoTune/webif/* /var/www
sudo chmod -R 777 /var/www

# remove old spotify client and install librespot
sudo rm /root/librespot-linux-armhf-raspberry_pi.zip
sudo apt-get -y install build-essential portaudio19-dev
sudo cp /opt/innotune/update/cache/InnoTune/librespot /root/librespot

# install shairport-sync from repository binary
if [ -f /usr/bin/shairport-sync ] && [ ! -f /usr/bin/shairport-sync_old ]; then
    sudo mv /usr/bin/shairport-sync /usr/bin/shairport-sync_old
fi
sudo cp /opt/innotune/update/cache/InnoTune/shairport-sync /usr/bin/shairport-sync
sudo chmod +x /usr/bin/shairport-sync
sudo systemctl disable shairport-sync 2>/dev/null
sudo systemctl stop shairport-sync 2>/dev/null

echo "30% - copied files" > /opt/innotune/settings/updatestatus.txt

# clone InnoTune mobile lms skin
sudo git clone https://github.com/sevelm/InnoPlayMobile.git /usr/share/squeezeboxserver/HTML/InnoPlayMobile
sudo rm -r /usr/share/squeezeboxserver/HTML/m
sudo cp -R /usr/share/squeezeboxserver/HTML/InnoPlayMobile/m /usr/share/squeezeboxserver/HTML/m
sudo rm -r /usr/share/squeezeboxserver/HTML/InnoPlayMobile

# LMS Wizard fix (completes form automatically, if wizard pops up)
sudo cp /opt/innotune/update/cache/InnoTune/wizard.html /usr/share/squeezeboxserver/HTML/EN/settings/server/wizard.html

# Add Crontabs
grep -q -F "*/5 * * * * /var/www/check_xplhub.sh" /var/spool/cron/crontabs/root || echo "*/5 * * * * /var/www/check_xplhub.sh" >> /var/spool/cron/crontabs/root

echo "35% - cloned innoplay mobile" > /opt/innotune/settings/updatestatus.txt
