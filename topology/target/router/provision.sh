#!/bin/bash
# Firewall
# Kept on Buster, prewikka not working on Bullseye

set -e
if [ -z $MILXCGUARD ] ; then exit 1; fi
DIR=`dirname $0`
cd `dirname $0`
echo "deb http://deb.debian.org/debian bookworm-backports main" | tee /etc/apt/sources.list.d/bookworm-backports.list
apt-get  update  --allow-releaseinfo-change

DEBIAN_FRONTEND=noninteractive UCF_FORCE_CONFFNEW=1 apt-get install -y -t bookworm-backports  suricata

#rm /etc/suricata/rules/*
cp local.rules /etc/suricata/rules/
sed -i -e 's/    HOME_NET:.*$/    HOME_NET: "[100.80.0.0\/16]"/' /etc/suricata/suricata.yaml


# only for stretch

systemctl enable suricata


# Firewall setup
echo -e '#!/bin/sh
iptables -P FORWARD DROP
iptables -A FORWARD -i eth0 -o eth1 -d 100.80.1.2 -j ACCEPT
iptables -A FORWARD -i eth0 -o eth1 -m state --state ESTABLISHED,RELATED -j ACCEPT
iptables -A FORWARD -i eth1 -o eth0 -j ACCEPT
exit 0' > /etc/rc.local
chmod +x /etc/rc.local

cp -ar BG_* /etc/alternatives/desktop-background
chmod 644 /etc/alternatives/desktop-background
