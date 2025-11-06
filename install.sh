#!/bin/bash
#
# Script d'installation de JoeyN64 Manager pour macOS
#

set -e

# Couleurs pour l'affichage
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Chemins
INSTALL_DIR="$HOME/.joey_manager"
LAUNCHAGENTS_DIR="$HOME/Library/LaunchAgents"
APPLICATIONS_DIR="/Applications"
APP_NAME="JoeyN64 Manager.app"

echo -e "${BLUE}"
echo "╔═══════════════════════════════════════╗"
echo "║   JoeyN64 Manager - Installation     ║"
echo "╔═══════════════════════════════════════╗"
echo -e "${NC}"

# Vérifier si Python 3 est installé
echo -e "${YELLOW}Vérification de Python 3...${NC}"
if ! command -v python3 &> /dev/null; then
    echo -e "${RED}✗ Python 3 n'est pas installé!${NC}"
    echo "Veuillez installer Python 3 depuis https://www.python.org/"
    exit 1
fi
echo -e "${GREEN}✓ Python 3 trouvé: $(python3 --version)${NC}"

# Vérifier la version de Python
PYTHON_VERSION=$(python3 -c 'import sys; print(".".join(map(str, sys.version_info[:2])))')
REQUIRED_VERSION="3.7"
if [ "$(printf '%s\n' "$REQUIRED_VERSION" "$PYTHON_VERSION" | sort -V | head -n1)" != "$REQUIRED_VERSION" ]; then
    echo -e "${RED}✗ Python $REQUIRED_VERSION ou supérieur requis (version actuelle: $PYTHON_VERSION)${NC}"
    exit 1
fi

# Créer le répertoire d'installation
echo -e "${YELLOW}Création du répertoire d'installation...${NC}"
mkdir -p "$INSTALL_DIR"
mkdir -p "$INSTALL_DIR/backups"
mkdir -p "$INSTALL_DIR/temp"
mkdir -p "$INSTALL_DIR/staging"
mkdir -p "$HOME/Library/Logs"
echo -e "${GREEN}✓ Répertoires créés${NC}"

# Installer watchdog pour le système staged write
echo -e "${YELLOW}Installation de watchdog (pour Staged Write)...${NC}"
if pip3 install watchdog --break-system-packages 2>/dev/null || pip3 install watchdog 2>/dev/null || pip3 install --user watchdog 2>/dev/null; then
    echo -e "${GREEN}✓ watchdog installé${NC}"
else
    echo -e "${YELLOW}⚠ watchdog non installé - Staged Write sera désactivé${NC}"
fi

# Copier les scripts
echo -e "${YELLOW}Installation des scripts...${NC}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

cp "$SCRIPT_DIR/joey_manager.py" "$INSTALL_DIR/"
cp "$SCRIPT_DIR/joey_gui.py" "$INSTALL_DIR/"
cp "$SCRIPT_DIR/joey_daemon.py" "$INSTALL_DIR/"
cp "$SCRIPT_DIR/joey_staged_write.py" "$INSTALL_DIR/"

chmod +x "$INSTALL_DIR/joey_manager.py"
chmod +x "$INSTALL_DIR/joey_gui.py"
chmod +x "$INSTALL_DIR/joey_daemon.py"
chmod +x "$INSTALL_DIR/joey_staged_write.py"

echo -e "${GREEN}✓ Scripts installés${NC}"

# Créer un alias pour la ligne de commande
echo -e "${YELLOW}Configuration de l'alias de ligne de commande...${NC}"
SHELL_RC=""
if [ -f "$HOME/.zshrc" ]; then
    SHELL_RC="$HOME/.zshrc"
elif [ -f "$HOME/.bashrc" ]; then
    SHELL_RC="$HOME/.bashrc"
elif [ -f "$HOME/.bash_profile" ]; then
    SHELL_RC="$HOME/.bash_profile"
fi

if [ -n "$SHELL_RC" ]; then
    # Vérifier si l'alias existe déjà
    if ! grep -q "alias joey=" "$SHELL_RC"; then
        echo "" >> "$SHELL_RC"
        echo "# JoeyN64 Manager" >> "$SHELL_RC"
        echo "alias joey='python3 $INSTALL_DIR/joey_manager.py'" >> "$SHELL_RC"
        echo "alias joey-gui='python3 $INSTALL_DIR/joey_gui.py'" >> "$SHELL_RC"
        echo -e "${GREEN}✓ Alias ajouté à $SHELL_RC${NC}"
        echo -e "${YELLOW}  Rechargez votre shell avec: source $SHELL_RC${NC}"
    else
        echo -e "${YELLOW}⚠ Alias déjà existant${NC}"
    fi
fi

# Installer le LaunchAgent pour le démarrage automatique
echo -e "${YELLOW}Installation du service de démarrage automatique...${NC}"
mkdir -p "$LAUNCHAGENTS_DIR"

# Créer le fichier plist avec les chemins corrects
cat > "$LAUNCHAGENTS_DIR/com.joeyn64.manager.daemon.plist" << EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.joeyn64.manager.daemon</string>
    
    <key>ProgramArguments</key>
    <array>
        <string>/usr/bin/python3</string>
        <string>$INSTALL_DIR/joey_daemon.py</string>
    </array>
    
    <key>RunAtLoad</key>
    <true/>
    
    <key>KeepAlive</key>
    <dict>
        <key>SuccessfulExit</key>
        <false/>
    </dict>
    
    <key>StandardOutPath</key>
    <string>$HOME/Library/Logs/joey_daemon.stdout.log</string>
    
    <key>StandardErrorPath</key>
    <string>$HOME/Library/Logs/joey_daemon.stderr.log</string>
    
    <key>WorkingDirectory</key>
    <string>$INSTALL_DIR</string>
    
    <key>EnvironmentVariables</key>
    <dict>
        <key>PATH</key>
        <string>/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin</string>
    </dict>
    
    <key>ThrottleInterval</key>
    <integer>10</integer>
</dict>
</plist>
EOF

echo -e "${GREEN}✓ Service installé${NC}"

# Demander si l'utilisateur veut démarrer le daemon maintenant
echo ""
read -p "Voulez-vous démarrer le service de surveillance automatique maintenant? (o/N) " -n 1 -r
echo
if [[ $REPLY =~ ^[OoYy]$ ]]; then
    echo -e "${YELLOW}Démarrage du service...${NC}"
    launchctl unload "$LAUNCHAGENTS_DIR/com.joeyn64.manager.daemon.plist" 2>/dev/null || true
    launchctl load "$LAUNCHAGENTS_DIR/com.joeyn64.manager.daemon.plist"
    echo -e "${GREEN}✓ Service démarré${NC}"
fi

# Créer une application .app pour un accès facile
echo -e "${YELLOW}Création de l'application...${NC}"
APP_DIR="$APPLICATIONS_DIR/$APP_NAME"

if [ -d "$APP_DIR" ]; then
    echo -e "${YELLOW}⚠ Application existante trouvée, suppression...${NC}"
    rm -rf "$APP_DIR"
fi

mkdir -p "$APP_DIR/Contents/MacOS"
mkdir -p "$APP_DIR/Contents/Resources"

# Créer le script de lancement
cat > "$APP_DIR/Contents/MacOS/JoeyN64Manager" << 'EOF'
#!/bin/bash
cd "$HOME/.joey_manager"
/usr/bin/python3 joey_gui.py
EOF

chmod +x "$APP_DIR/Contents/MacOS/JoeyN64Manager"

# Créer le Info.plist
cat > "$APP_DIR/Contents/Info.plist" << EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleDevelopmentRegion</key>
    <string>en</string>
    <key>CFBundleExecutable</key>
    <string>JoeyN64Manager</string>
    <key>CFBundleIdentifier</key>
    <string>com.joeyn64.manager</string>
    <key>CFBundleInfoDictionaryVersion</key>
    <string>6.0</string>
    <key>CFBundleName</key>
    <string>JoeyN64 Manager</string>
    <key>CFBundlePackageType</key>
    <string>APPL</string>
    <key>CFBundleShortVersionString</key>
    <string>1.0</string>
    <key>CFBundleVersion</key>
    <string>1</string>
    <key>LSMinimumSystemVersion</key>
    <string>10.13</string>
    <key>NSHighResolutionCapable</key>
    <true/>
</dict>
</plist>
EOF

echo -e "${GREEN}✓ Application créée dans $APPLICATIONS_DIR${NC}"

# Créer un script de désinstallation
cat > "$INSTALL_DIR/uninstall.sh" << 'EOF'
#!/bin/bash
echo "Désinstallation de JoeyN64 Manager..."

# Arrêter le service
launchctl unload "$HOME/Library/LaunchAgents/com.joeyn64.manager.daemon.plist" 2>/dev/null || true

# Supprimer les fichiers
rm -rf "$HOME/.joey_manager"
rm -f "$HOME/Library/LaunchAgents/com.joeyn64.manager.daemon.plist"
rm -rf "/Applications/JoeyN64 Manager.app"

# Supprimer les alias du shell
for RC in "$HOME/.zshrc" "$HOME/.bashrc" "$HOME/.bash_profile"; do
    if [ -f "$RC" ]; then
        sed -i.bak '/# JoeyN64 Manager/d' "$RC"
        sed -i.bak '/alias joey=/d' "$RC"
        sed -i.bak '/alias joey-gui=/d' "$RC"
        rm -f "${RC}.bak"
    fi
done

echo "✓ Désinstallation terminée"
EOF

chmod +x "$INSTALL_DIR/uninstall.sh"

# Résumé
echo ""
echo -e "${GREEN}"
echo "╔═══════════════════════════════════════╗"
echo "║     Installation terminée! 🎉        ║"
echo "╚═══════════════════════════════════════╝"
echo -e "${NC}"
echo ""
echo -e "${BLUE}Comment utiliser JoeyN64 Manager:${NC}"
echo ""
echo -e "${YELLOW}1. Interface Graphique:${NC}"
echo "   • Ouvrez l'application 'JoeyN64 Manager' depuis /Applications"
echo "   • Ou tapez: joey-gui"
echo ""
echo -e "${YELLOW}2. Ligne de commande:${NC}"
echo "   • joey find       - Trouver le JoeyN64"
echo "   • joey clean      - Nettoyer les métadonnées"
echo "   • joey remount    - Remonter proprement"
echo "   • joey transfer --file ROM.n64"
echo "   • joey backup     - Sauvegarder les saves"
echo ""
echo -e "${YELLOW}3. Service automatique:${NC}"
echo "   • Démarre automatiquement au démarrage"
echo "   • Nettoie automatiquement les métadonnées"
echo "   • Contrôle: launchctl [start|stop] com.joeyn64.manager.daemon"
echo ""
echo -e "${YELLOW}Logs:${NC}"
echo "   ~/Library/Logs/joey_manager.log"
echo "   ~/Library/Logs/joey_daemon.log"
echo ""
echo -e "${YELLOW}Sauvegardes:${NC}"
echo "   ~/.joey_manager/backups/"
echo ""
echo -e "${YELLOW}Désinstallation:${NC}"
echo "   $INSTALL_DIR/uninstall.sh"
echo ""
echo -e "${GREEN}Branchez votre JoeyN64 et lancez l'application!${NC}"
echo ""
