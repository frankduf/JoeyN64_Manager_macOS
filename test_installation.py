#!/usr/bin/env python3
"""
Script de test pour JoeyN64 Manager
Vérifie que tous les composants fonctionnent correctement
"""

import sys
import os
import subprocess
from pathlib import Path
import json

# Couleurs
GREEN = '\033[0;32m'
RED = '\033[0;31m'
YELLOW = '\033[1;33m'
BLUE = '\033[0;34m'
NC = '\033[0m'  # No Color


def print_test(name, passed, message=""):
    """Afficher le résultat d'un test"""
    if passed:
        print(f"{GREEN}✓{NC} {name}")
        if message:
            print(f"  {message}")
    else:
        print(f"{RED}✗{NC} {name}")
        if message:
            print(f"  {RED}{message}{NC}")
    return passed


def test_python_version():
    """Tester la version de Python"""
    version = sys.version_info
    required = (3, 7)
    passed = version >= required
    
    return print_test(
        "Version Python",
        passed,
        f"Python {version.major}.{version.minor}.{version.micro} "
        f"({'OK' if passed else f'Requis: {required[0]}.{required[1]}+'})"
    )


def test_tkinter():
    """Tester si tkinter est disponible"""
    try:
        import tkinter
        return print_test("Tkinter (GUI)", True, "Module disponible")
    except ImportError as e:
        return print_test("Tkinter (GUI)", False, f"Module manquant: {e}")


def test_installation_directory():
    """Tester si le répertoire d'installation existe"""
    install_dir = Path.home() / '.joey_manager'
    passed = install_dir.exists()
    
    return print_test(
        "Répertoire d'installation",
        passed,
        str(install_dir) if passed else "Non trouvé"
    )


def test_scripts():
    """Tester si les scripts sont présents"""
    install_dir = Path.home() / '.joey_manager'
    scripts = ['joey_manager.py', 'joey_gui.py', 'joey_daemon.py']
    
    all_found = True
    for script in scripts:
        path = install_dir / script
        if not path.exists():
            print_test(f"  • {script}", False, "Manquant")
            all_found = False
        else:
            print_test(f"  • {script}", True)
    
    return all_found


def test_config():
    """Tester la configuration"""
    config_file = Path.home() / '.joey_manager' / 'config.json'
    
    if not config_file.exists():
        return print_test("Configuration", False, "Fichier config.json manquant")
    
    try:
        with open(config_file, 'r') as f:
            config = json.load(f)
        
        required_keys = ['joey_volume_name', 'auto_clean', 'auto_backup']
        missing = [k for k in required_keys if k not in config]
        
        if missing:
            return print_test(
                "Configuration",
                False,
                f"Clés manquantes: {', '.join(missing)}"
            )
        
        return print_test("Configuration", True, f"{len(config)} paramètres")
    
    except json.JSONDecodeError as e:
        return print_test("Configuration", False, f"JSON invalide: {e}")


def test_launchagent():
    """Tester le LaunchAgent"""
    plist = Path.home() / 'Library' / 'LaunchAgents' / 'com.joeyn64.manager.daemon.plist'
    passed = plist.exists()
    
    return print_test(
        "LaunchAgent (démarrage auto)",
        passed,
        "Installé" if passed else "Non installé"
    )


def test_application():
    """Tester l'application"""
    app = Path('/Applications') / 'JoeyN64 Manager.app'
    passed = app.exists()
    
    return print_test(
        "Application macOS",
        passed,
        str(app) if passed else "Non installée"
    )


def test_logs_directory():
    """Tester le répertoire des logs"""
    logs_dir = Path.home() / 'Library' / 'Logs'
    passed = logs_dir.exists()
    
    return print_test(
        "Répertoire des logs",
        passed,
        str(logs_dir) if passed else "Non trouvé"
    )


def test_import_manager():
    """Tester l'import du module manager"""
    install_dir = Path.home() / '.joey_manager'
    sys.path.insert(0, str(install_dir))
    
    try:
        from joey_manager import JoeyN64Manager
        manager = JoeyN64Manager()
        return print_test("Import JoeyN64Manager", True, "Module chargé")
    except Exception as e:
        return print_test("Import JoeyN64Manager", False, str(e))


def test_diskutil():
    """Tester si diskutil est disponible"""
    try:
        result = subprocess.run(
            ['diskutil', 'list'],
            capture_output=True,
            check=True
        )
        return print_test("Utilitaire diskutil", True, "Disponible")
    except (subprocess.CalledProcessError, FileNotFoundError) as e:
        return print_test("Utilitaire diskutil", False, str(e))


def test_joey_detection():
    """Tester la détection du JoeyN64"""
    install_dir = Path.home() / '.joey_manager'
    sys.path.insert(0, str(install_dir))
    
    try:
        from joey_manager import JoeyN64Manager
        manager = JoeyN64Manager()
        joey = manager.find_joey_device()
        
        if joey:
            return print_test("Détection JoeyN64", True, f"Trouvé: {joey}")
        else:
            return print_test(
                "Détection JoeyN64",
                False,
                "Non branché (ce n'est pas une erreur si vous ne l'avez pas branché)"
            )
    except Exception as e:
        return print_test("Détection JoeyN64", False, str(e))


def test_daemon_status():
    """Tester l'état du daemon"""
    try:
        result = subprocess.run(
            ['launchctl', 'list'],
            capture_output=True,
            text=True,
            check=True
        )
        
        if 'com.joeyn64.manager.daemon' in result.stdout:
            return print_test("Daemon", True, "En cours d'exécution")
        else:
            return print_test("Daemon", False, "Non démarré")
    except subprocess.CalledProcessError as e:
        return print_test("Daemon", False, str(e))


def main():
    """Exécuter tous les tests"""
    print(f"\n{BLUE}═══════════════════════════════════════{NC}")
    print(f"{BLUE}   Tests de JoeyN64 Manager pour macOS{NC}")
    print(f"{BLUE}═══════════════════════════════════════{NC}\n")
    
    tests = [
        ("Environnement", [
            test_python_version,
            test_tkinter,
            test_diskutil,
        ]),
        ("Installation", [
            test_installation_directory,
            test_scripts,
            test_config,
            test_logs_directory,
        ]),
        ("Intégration macOS", [
            test_launchagent,
            test_application,
            test_daemon_status,
        ]),
        ("Fonctionnalité", [
            test_import_manager,
            test_joey_detection,
        ]),
    ]
    
    total_tests = 0
    passed_tests = 0
    
    for category, category_tests in tests:
        print(f"\n{YELLOW}━━━ {category} ━━━{NC}\n")
        
        for test in category_tests:
            total_tests += 1
            if test():
                passed_tests += 1
    
    # Résumé
    print(f"\n{BLUE}═══════════════════════════════════════{NC}")
    
    if passed_tests == total_tests:
        print(f"{GREEN}✓ Tous les tests réussis! ({passed_tests}/{total_tests}){NC}")
        print(f"\n{GREEN}JoeyN64 Manager est prêt à être utilisé!{NC}")
        print(f"\nCommandes disponibles:")
        print(f"  • joey find       - Trouver le JoeyN64")
        print(f"  • joey clean      - Nettoyer les métadonnées")
        print(f"  • joey-gui        - Lancer l'interface graphique")
        return 0
    else:
        print(f"{RED}✗ {total_tests - passed_tests} test(s) échoué(s) ({passed_tests}/{total_tests} réussis){NC}")
        print(f"\n{YELLOW}Vérifiez les erreurs ci-dessus et réexécutez l'installation si nécessaire.{NC}")
        return 1


if __name__ == '__main__':
    sys.exit(main())
