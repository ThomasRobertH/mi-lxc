#!/usr/bin/env python3
import curses
import os
import subprocess
import sys
import yaml

WORK_DIR =os.getcwd()


def load_yaml(filepath):
    if not os.path.exists(filepath):
        return {}
    with open(filepath, "r") as f:
        return yaml.safe_load(f) or {}


def parse_hosts(group_data):
    """
    Parses group data from YAML to extract a list of dictionaries containing 'nom' and 'ip'.
    This version specifically handles the structure where host details are under 'interfaces[interface_name].ipv4'.
    Assumes the root element providing hosts is under the key 'hosts'.
    """
    hosts = []
    raw_hosts = group_data.get("hosts", group_data)

    if not isinstance(raw_hosts, dict):
        # If raw_hosts isn't a dictionary (e.g., if it's None or a list), we cannot proceed with the expected structure.
        return []

    for name, info in raw_hosts.items():
        host_name = str(name) # The host name comes from the key itself (dmz, ldap)
        ip_value = ""

        if isinstance(info, dict):
            # Navigate through the known structure: network -> interfaces -> ipv4
            network_data = info.get("network", {})
            interfaces = network_data.get("interfaces")

            if isinstance(interfaces, dict):
                found_ips = []
                for interface_config in interfaces.values():
                    if isinstance(interface_config, dict) and "ipv4" in interface_config:
                        # Found an IPv4 address for this interface
                        ip_value = str(interface_config["ipv4"]) # Temporarily set to capture the last found IP
                        found_ips.append(str(interface_config["ipv4"]))

                if found_ips:
                    # Join all found IPs with " || "
                    ip_value = " || ".join(found_ips)

        hosts.append({"name": host_name, "ip": ip_value})

    # Sort so any host with 'router' in the name appears first, then alphabetically
    hosts.sort(key=lambda h: (0 if "router" in h["name"].lower() else 1, h["name"]))
    return hosts


def build_tree(base_dir):
    main_yml = load_yaml(os.path.join(base_dir, "main.yml"))

    # Extract disabled networks from main.yml
    disabled = set()
    disabled_section = main_yml.get("disabled", [])
    if isinstance(disabled_section, list):
        disabled = set(str(x) for x in disabled_section)
    elif isinstance(disabled_section, dict):
        disabled = set(str(k) for k in disabled_section.keys())

    networks = []
    for entry in sorted(os.listdir(base_dir)):
        full_path = os.path.join(base_dir, entry)
        if not os.path.isdir(full_path) or entry.startswith("."): # Check for directory and hidden files/folders # Check for directory and hidden files/folders # Check for directory and hidden files/folders
            continue
        if entry in disabled:
            continue

        group_yml_path = os.path.join(full_path, "group.yml")
        if os.path.exists(group_yml_path):
            group_data = load_yaml(group_yml_path)
            hosts = parse_hosts(group_data)
            networks.append({
                "name": entry,
                "expanded": False,
                "hosts": hosts,
            })
    return networks


def run_cmd(cmd_list):
    """Launches the command detached in the background."""
    subprocess.Popen(
        cmd_list,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )


def get_flat_items(networks):
    """Flattens the visible tree into a list of navigable rows."""
    items = []
    for net_idx, net in enumerate(networks):
        items.append({
            "type": "network",
            "net_idx": net_idx,
            "name": net["name"],
            "expanded": net["expanded"],
            "count": len(net["hosts"]),
        })
        if net["expanded"]:
            for host in net["hosts"]:
                items.append({
                    "type": "host",
                    "net_idx": net_idx,
                    "name": host["name"],
                    "ip": host["ip"],
                })
    return items


def draw_popup(stdscr, title, lines):
    h, w = stdscr.getmaxyx()
    box_w = max(len(title) + 6, max(len(l) for l in lines) + 6, 44)
    box_h = len(lines) + 4
    start_y = max(0, (h - box_h) // 2)
    start_x = max(0, (w - box_w) // 2)

    win = curses.newwin(box_h, box_w, start_y, start_x)
    win.box()
    win.addstr(0, 2, f" {title} ", curses.A_BOLD)
    for idx, line in enumerate(lines):
        win.addstr(2 + idx, 3, line[: box_w - 6])
    win.refresh()
    return win


def prompt_confirm(stdscr, node_name):
    draw_popup(
        stdscr,
        "CONFIRM DESTROY",
        [f"Destroy '{node_name}'?", "", "Press [y] to confirm, any key to cancel."],
    )
    ch = stdscr.getch()
    return ch in (ord("y"), ord("Y"))


def prompt_username(stdscr, node_name):
    curses.curs_set(1)
    user_str = ""
    while True:
        draw_popup(
            stdscr,
            f"DISPLAY: {node_name}",
            [
                "Enter username (no spaces):",
                f"> {user_str}_",
                "",
                "[Enter] Execute   [Esc] Cancel",
            ],
        )
        ch = stdscr.getch()
        if ch in (10, 13):  # Enter
            curses.curs_set(0)
            return user_str if user_str else None
        elif ch == 27:  # Esc
            curses.curs_set(0)
            return None
        elif ch in (curses.KEY_BACKSPACE, 127, 8):
            user_str = user_str[:-1]
        elif 33 <= ch <= 126:  # Printable ASCII excluding space (32)
            user_str += chr(ch)


def handle_host_menu(stdscr, node_name, network_name):
    options = [
        "1. Create",
        "2. Destroy",
        "3. Attach root",
        "4. Display user@",
        "Cancel",
    ]
    sel = 0
    while True:
        h, w = stdscr.getmaxyx()
        box_w = 38
        box_h = len(options) + 4
        win = curses.newwin(box_h, box_w, (h - box_h) // 2, (w - box_w) // 2)
        win.keypad(True)
        win.box()
        win.addstr(0, 2, f" Node: {node_name} ", curses.A_BOLD)

        for idx, opt in enumerate(options):
            attr = curses.A_REVERSE if idx == sel else curses.A_NORMAL
            win.addstr(2 + idx, 3, opt.ljust(box_w - 6), attr)
        win.refresh()

        ch = win.getch()
        if ch in (curses.KEY_UP, ord("k")):
            sel = (sel - 1) % len(options)
        elif ch in (curses.KEY_DOWN, ord("j")):
            sel = (sel + 1) % len(options)
        elif ch in (27, ord("q")):
            return
        elif ch in (10, 13):
            if sel == 0:  # Create
                run_cmd([
                    "xfce4-terminal",
                    f"--working-directory={WORK_DIR}",
                    "-x", "snster", "create", f"{network_name}-{node_name}",
                ])
                return
            elif sel == 1:  # Destroy
                if prompt_confirm(stdscr, node_name):
                    run_cmd([
                        "xfce4-terminal",
                        f"--working-directory={WORK_DIR}",
                        "-x", "snster", "destroy", f"{network_name}-{node_name}",
                    ])
                return
            elif sel == 2:  # Attach root
                user = prompt_username(stdscr, node_name)
                #en fait si user est non vide, il faut lui concaténer @
                if user:
                    user = f"{user}@"
                else:
                    user ="root@"
                run_cmd([
                    "xfce4-terminal",
                    "--color-bg=#261CAC",
                    f"--working-directory={WORK_DIR}",
                    "-x", "snster", "attach", f"{user}{network_name}-{node_name}",
                ])
                return
            elif sel == 3:  # Display user@
                user = prompt_username(stdscr, node_name)
                if user:
                    #could you alter the command to open a new terminal, run this command and then execute bash.
                    run_cmd([
                        "xfce4-terminal",
                        f"--working-directory={WORK_DIR}",
                        "-x","nohup", "snster", "display", f"{user}@{network_name}-{node_name}",
                    ])
                else:
                    draw_popup(stdscr, "Erreur", ["Aucun username fourni", "le bureau sera lancé pour l'utilisateur local par défaut debian"])
                    stdscr.getch()
                    run_cmd([
                        "xfce4-terminal",
                        f"--working-directory={WORK_DIR}",
                        "-x", "nohup", "snster", "display", f"{network_name}-{node_name}",
                    ])
                return
            else:
                return


def main(stdscr):
    curses.curs_set(0)
    curses.use_default_colors()
    base_dir = os.getcwd()
    networks = build_tree(base_dir)

    if not networks:
        stdscr.addstr(0, 0, f"No active networks with group.yml found in {base_dir}")
        stdscr.addstr(2, 0, "Press any key to exit...")
        stdscr.getch()
        return

    cursor = 0
    scroll_offset = 0

    while True:
        stdscr.erase()
        h, w = stdscr.getmaxyx()
        items = get_flat_items(networks)
        cursor = max(0, min(cursor, len(items) - 1))

        # Header & Footer
        header = f" MI-LXC Manager ({base_dir}) "
        footer = " [Up/Down] Navigate  [Enter/Space] Fold/Select  [r] Reload  [q] Quit "
        stdscr.addstr(0, 0, header.ljust(w - 1), curses.A_REVERSE)
        stdscr.addstr(h - 1, 0, footer[: w - 1].ljust(w - 1), curses.A_REVERSE)

        # Viewport scrolling
        list_height = h - 2
        if cursor < scroll_offset:
            scroll_offset = cursor
        elif cursor >= scroll_offset + list_height:
            scroll_offset = cursor - list_height + 1

        for row_idx in range(list_height):
            item_idx = scroll_offset + row_idx
            if item_idx >= len(items):
                break
            item = items[item_idx]
            attr = curses.A_REVERSE if item_idx == cursor else curses.A_NORMAL

            if item["type"] == "network":
                arrow = "▼" if item["expanded"] else "▶"
                line = f" {arrow} {item['name']} ({item['count']} hosts)"
                stdscr.addstr(1 + row_idx, 0, line[: w - 1].ljust(w - 1), attr | curses.A_BOLD)
            else:
                ip_str = f" [{item['ip']}]" if item["ip"] else ""
                line = f"     ├─ {item['name']}{ip_str}"
                stdscr.addstr(1 + row_idx, 0, line[: w - 1].ljust(w - 1), attr)

        stdscr.refresh()
        ch = stdscr.getch()

        if ch in (ord("q"), ord("Q")):
            break
        elif ch in (ord("r"), ord("R")):
            networks = build_tree(base_dir)
        elif ch in (curses.KEY_UP, ord("k")):
            cursor = max(0, cursor - 1)
        elif ch in (curses.KEY_DOWN, ord("j")):
            cursor = min(len(items) - 1, cursor + 1)
        elif ch in (curses.KEY_RIGHT, ord("l")):
            curr = items[cursor]
            if curr["type"] == "network":
                networks[curr["net_idx"]]["expanded"] = True
        elif ch in (curses.KEY_LEFT, ord("h")):
            curr = items[cursor]
            if curr["type"] == "network":
                networks[curr["net_idx"]]["expanded"] = False
            else:
                networks[curr["net_idx"]]["expanded"] = False
                cursor = next(
                    i for i, x in enumerate(items)
                    if x["type"] == "network" and x["net_idx"] == curr["net_idx"]
                )
        elif ch in (10, 13, ord(" ")):
            curr = items[cursor]
            if curr["type"] == "network":
                networks[curr["net_idx"]]["expanded"] = not networks[curr["net_idx"]]["expanded"]
            else:
                #je veux ajouter le nom du "network" auquel appartient le host pour l'envoyer à la fonction handle_host_menu
                handle_host_menu(stdscr, curr["name"], networks[curr["net_idx"]]["name"])


if __name__ == "__main__":
    curses.wrapper(main)
