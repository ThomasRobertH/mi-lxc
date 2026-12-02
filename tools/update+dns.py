#!/bin/bash

# Vérification des droits root
if [[ $EUID -ne 0 ]]; then
   echo "Ce script doit être exécuté en tant que root ou avec sudo."
   exit 1
fi

# Parcours des répertoires correspondants aux préfixes demandés
for cont in /var/lib/lxc/mi-target* /var/lib/lxc/mi-isp-a* /var/lib/lxc/mi-mica*; do
    # Vérifie que le chemin correspond bien à un répertoire existant
    if [[ -d "$cont" ]]; then
        resolv_file="$cont/overlay/delta/etc/resolv.conf"
        
        # S'assure que le dossier /etc existe dans le conteneur pour éviter toute erreur
        mkdir -p "$cont/etc"
        
        # Ajoute la ligne à la fin du fichier (le crée s'il n'existe pas)
        echo "nameserver 10.0.2.3" >> "$resolv_file"
        echo "Mis à jour : $resolv_file"
    fi
done
