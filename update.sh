#!/bin/bash

################################################################################
################################################################################
##                                                                            ##
##                                 update.sh                                  ##
##                                                                            ##
## Directory:   /opt/innotune/update/cache/InnoTune/                          ##
## Created  :   24.08.2017 (date of initial git commit)                       ##
## Edited   :   28.07.2020                                                    ##
## Company  :   InnoTune elektrotechnik Severin Elmecker                      ##
## Email    :   office@innotune.at                                            ##
## Website  :   https://innotune.at/                                          ##
## Git      :   https://github.com/sevelm/InnoTune/                           ##
## Authors  :   Alexander Elmecker                                            ##
##              Severin Elmecker                                              ##
##              Julian Hoerbst                                                ##
##                                                                            ##
################################################################################
##                                                                            ##
##                                Description                                 ##
##                                                                            ##
## This script runs after the new software was downloaded. First it runs the  ##
## main (generic) update with the following update00X files depending on      ##
## which updates are already installed.                                       ##
##                                                                            ##
##                                 References                                 ##
## /var/www/update.sh                                                         ##
##                                                                            ##
################################################################################
################################################################################

echo "running latest update"

# This release only updates the backup facility on the last Tinkerboard image.
checkout=/opt/innotune/update/cache/InnoTune
if [[ "$(cat /var/www/version.txt)" == 'V.2026.22.05-001' ]]; then
    gitcmd=(/usr/bin/git --no-replace-objects -c "safe.directory=$checkout" -C "$checkout")
    if ! revision=$("${gitcmd[@]}" rev-parse --verify 'HEAD^{commit}') ||
       [[ ! "$revision" =~ ^[0-9a-f]{40}$ ]] ||
       ! target=$("${gitcmd[@]}" cat-file blob "$revision:version.txt"); then
        echo "Fehler beim Lesen der Updateversion" | tee /opt/innotune/settings/updatestatus.txt >&2
        exit 74
    fi
    if [[ "$target" == 'V.2026.12.11-004' ]]; then
        exec "$checkout/webif/update/generic.sh" --backup-only "$revision"
    fi
fi

# generic commands for every update
/opt/innotune/update/cache/InnoTune/webif/update/generic.sh
if [[ $? -eq 74 ]]; then exit 74; fi

# run the latest update scripts version that is not installed yet
# the cnt number should select the script updateXXX, where XXX = cnt + 1
cnt=$(cat /opt/innotune/settings/update_cnt.txt)
if [[ "$cnt" -ge "1" ]]; then
    /var/www/update/update002.sh
else
    /var/www/update/update001.sh
fi
