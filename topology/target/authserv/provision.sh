#!/bin/bash
# Target LDAP
set -e
if [ -z $MILXCGUARD ] ; then exit 1; fi
DIR=`dirname $0`
cd `dirname $0`
MASTERP=kerberostp

# LDAP server
apt-get update && apt-get install -y debconf-utils

cat <<EOF | debconf-set-selections
krb5-config krb5-config/default_realm string TARGET.MILXC
krb5-config krb5-config/kerberos_servers string authserv.target.milxc
krb5-config krb5-config/admin_server string admin.target.milxc
krb5-config krb5-config/add_servers boolean true
krb5-config krb5-config/add_servers_realm string TARGET.MILXC
krb5-config krb5-config/read_conf boolean true
EOF

timedatectl set-timezone Europe/Paris
DEBIAN_FRONTEND=noninteractive apt-get install -y  krb5-kdc krb5-admin-server
kdb5_util create -s -P  ${MASTERP}

REALM="TARGET.MILXC"
ADMIN_PRINCIPAL="admin/admin@${REALM}"


# 1. Créer le principal administrateur sans invite interactive
kadmin.local -q "addprinc -pw '${ADMIN_PASSWORD}' ${ADMIN_PRINCIPAL}"

# 2. Configurer les droits ACL pour les administrateurs
echo "*/admin@${REALM} *" |  tee /etc/krb5kdc/kadm5.acl > /dev/null

# mets rdns aa faux
sed -i -E 's/^(\s*rdns\s*=\s*)true/\1false/i' /etc/krb5.conf

# 3. Redémarrer le serveur d'administration pour appliquer l'ACL
systemctl restart krb5-admin-server
