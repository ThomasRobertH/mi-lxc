find . -mindepth 1 -maxdepth 1 -type d -exec sh -c '
  for dir do
    if [ -f "$dir/provision.sh" ]; then
      echo "" >> "$dir/provision.sh"
      echo "cp -ar BG_* /etc/alternatives/desktop-background" >> "$dir/provision.sh"
      echo "chmod 644 /etc/alternatives/desktop-background" >> "$dir/provision.sh"
    fi
  done
' sh {} +
