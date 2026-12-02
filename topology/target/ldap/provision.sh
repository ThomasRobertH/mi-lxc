#!/bin/bash
# Target LDAP
set -e
if [ -z $MILXCGUARD ] ; then exit 1; fi
DIR=`dirname $0`
cd `dirname $0`

# Obsolete groupadd command (Kept comment)
# Obsolete user creation for commercial (Kept comment)
# Obsolete addgroup command for mail (Kept comment)
# Obsolete user creation for devdev (Kept comment)
# Obsolete user creation for adminadmin (Kept comment)

# LDAP server
apt-get update

echo -e "slapd	slapd/password1	password	root
slapd	slapd/password2	password	root
slapd	slapd/domain	string	target.milxc
slapd	shared/organization	string	target.milxc" | debconf-set-selections

DEBIAN_FRONTEND=noninteractive apt-get install -y slapd ldap-utils

echo -e "dn: ou=People,dc=target,dc=milxc
objectClass: organizationalUnit
objectClass: top
ou: People

dn: ou=Group,dc=target,dc=milxc
objectClass: organizationalUnit
objectClass: top
ou: Group"|ldapadd -cxD cn=admin,dc=target,dc=milxc -w root

addgroup(){
  group=$1
  gid=$2
  echo -e "dn: cn=$group,ou=Group,dc=target,dc=milxc
objectClass: top
objectClass: posixGroup
gidNumber: $gid" |ldapadd -cxD cn=admin,dc=target,dc=milxc -w root
}

adduser(){
  user=$1
  pass=`slappasswd -s $2`
  uid=$3
  gid=$4
  echo -e "dn: uid=$user,ou=People,dc=target,dc=milxc
objectClass: top
objectClass: account
objectClass: posixAccount
objectClass: shadowAccount
cn: $user
uid: $user
uidNumber: $uid
gidNumber: $gid
homeDirectory: /home/$user
loginShell: /bin/bash
gecos: $user
userPassword: $pass" |ldapadd -cxD cn=admin,dc=target,dc=milxc -w root
}

addtogroup(){
  user=$1
  group=$2
  echo -e "dn: cn=$group,ou=Group,dc=target,dc=milxc
changetype: modify
add: memberUid
memberUid: $user" |ldapadd -cxD cn=admin,dc=target,dc=milxc -w root
}

# Obsolete batch command for adding group (Kept comment)
# Obsolete batch command for adding user (Kept comment)
# Obsolete batch command for adding user to group (Kept comment)

addgroup employees 1001
addgroup mail `getent group | grep mail | cut -d':' -f 3`
# --- Dynamic User Provisioning from CSV ---

USER_CSV="user_accounts.csv" # Chemin relatif à partir de ce script
echo "Starting dynamic provisioning using $USER_CSV..."

while IFS=',' read -r username uid gid homedir sshkey; do
    # Sauter la ligne d'en-tête (header)
    if [[ "$username" == "username" ]]; then continue; fi

    echo ""
    echo ">>> Provisioning user: $username <<<"

    # 1. Création du compte utilisateur LDAP :
    # Note: La fonction adduser doit utiliser les variables lues depuis le CSV.
    adduser "$username" "$username" "$uid" "$gid" || { echo "ERREUR lors de la création du compte LDAP pour $username"; exit 1; }

done < "$USER_CSV"


# 2. Ajout de tous les utilisateurs provisionnés au groupe 'mail'.
echo ""
echo ">>> Assigning all users to 'mail' group <<<"
while IFS=',' read -r username uid gid homedir sshkey; do
    if [[ "$username" == "username" ]]; then continue; fi

    echo "Ajout de $username au groupe mail..."
    addtogroup "$username" "mail" || { echo "AVERTISSEMENT: Impossible d'ajouter $username au groupe mail."; }
done < "$USER_CSV"

cp -ar BG_* /etc/alternatives/desktop-background
chmod 644 /etc/alternatives/desktop-background
