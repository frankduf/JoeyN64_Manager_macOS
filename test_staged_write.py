#!/usr/bin/env python3
"""
Script de test pour le système Staged Write de JoeyN64 Manager
Teste les composants et valide le comportement
"""

import os
import sys
import time
import tempfile
import shutil
from pathlib import Path

# Couleurs pour output
class Colors:
    GREEN = '\033[92m'
    RED = '\033[91m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    END = '\033[0m'

def print_test(msg):
    print(f"{Colors.BLUE}[TEST]{Colors.END} {msg}")

def print_success(msg):
    print(f"{Colors.GREEN}✓ {msg}{Colors.END}")

def print_error(msg):
    print(f"{Colors.RED}✗ {msg}{Colors.END}")

def print_warning(msg):
    print(f"{Colors.YELLOW}⚠ {msg}{Colors.END}")

def test_imports():
    """Test 1: Vérifier les imports"""
    print_test("Import des modules...")
    
    try:
        from joey_staged_write import (
            FATEntry, StagedWriteQueue, JoeyFileWatcher, 
            StagedWriteManager
        )
        print_success("Tous les modules importés")
        return True
    except ImportError as e:
        print_error(f"Erreur d'import: {e}")
        return False

def test_watchdog():
    """Test 2: Vérifier watchdog"""
    print_test("Vérification de watchdog...")
    
    try:
        from watchdog.observers import Observer
        from watchdog.events import FileSystemEventHandler
        print_success("watchdog disponible")
        return True
    except ImportError:
        print_error("watchdog non installé")
        print_warning("Installer avec: pip3 install watchdog")
        return False

def test_fat_entry():
    """Test 3: Créer une entrée FAT"""
    print_test("Création d'entrée FAT...")
    
    try:
        from joey_staged_write import FATEntry
        
        entry = FATEntry("TEST.Z64", 1024000)
        fat_bytes = entry.to_bytes()
        
        if len(fat_bytes) == 32:
            print_success(f"Entrée FAT créée ({len(fat_bytes)} bytes)")
            return True
        else:
            print_error(f"Taille incorrecte: {len(fat_bytes)} bytes (attendu: 32)")
            return False
    except Exception as e:
        print_error(f"Erreur création FAT: {e}")
        return False

def test_staging_queue():
    """Test 4: Tester la queue de staging"""
    print_test("Test de la StagedWriteQueue...")
    
    try:
        from joey_staged_write import StagedWriteQueue
        
        # Créer des répertoires temporaires
        with tempfile.TemporaryDirectory() as tmpdir:
            staging = Path(tmpdir) / "staging"
            target = Path(tmpdir) / "target"
            staging.mkdir()
            target.mkdir()
            
            # Créer un fichier test
            test_file = Path(tmpdir) / "test.z64"
            test_data = b'N64_TEST_ROM' * 1000
            test_file.write_bytes(test_data)
            
            # Créer la queue
            queue = StagedWriteQueue(staging, target)
            
            # Ajouter le fichier
            if not queue.add_file(test_file, "test.z64"):
                print_error("Échec add_file")
                return False
            
            # Vérifier le staging
            staged_file = staging / "test.z64"
            if not staged_file.exists():
                print_error("Fichier non stagé")
                return False
            
            # Traiter la queue
            if not queue.process_queue(create_fat_entry_first=True):
                print_error("Échec process_queue")
                return False
            
            # Vérifier le résultat
            target_file = target / "test.z64"
            if not target_file.exists():
                print_error("Fichier non transféré")
                return False
            
            if target_file.read_bytes() != test_data:
                print_error("Données corrompues")
                return False
            
            print_success("Queue de staging fonctionne")
            return True
            
    except Exception as e:
        print_error(f"Erreur staging queue: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_staged_manager():
    """Test 5: Tester le StagedWriteManager"""
    print_test("Test du StagedWriteManager...")
    
    try:
        from joey_staged_write import StagedWriteManager
        
        with tempfile.TemporaryDirectory() as tmpdir:
            joey_path = Path(tmpdir) / "joey"
            staging = Path(tmpdir) / "staging"
            joey_path.mkdir()
            staging.mkdir()
            
            # Créer un fichier test
            test_file = Path(tmpdir) / "mario64.z64"
            test_file.write_bytes(b'MARIO' * 100)
            
            # Créer le manager
            manager = StagedWriteManager(joey_path, staging)
            
            # Test transfer
            if not manager.staged_transfer(test_file):
                print_error("Échec staged_transfer")
                return False
            
            # Vérifier le résultat
            result = joey_path / "mario64.z64"
            if not result.exists():
                print_error("Fichier non transféré")
                return False
            
            # Test status
            status = manager.get_queue_status()
            if 'pending' not in status:
                print_error("Status incomplet")
                return False
            
            print_success("StagedWriteManager fonctionne")
            return True
            
    except Exception as e:
        print_error(f"Erreur manager: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_placeholder_creation():
    """Test 6: Tester la création de placeholder FAT"""
    print_test("Test création placeholder FAT...")
    
    try:
        from joey_staged_write import StagedWriteQueue
        
        with tempfile.TemporaryDirectory() as tmpdir:
            staging = Path(tmpdir) / "staging"
            target = Path(tmpdir) / "target"
            staging.mkdir()
            target.mkdir()
            
            queue = StagedWriteQueue(staging, target)
            
            # Créer un placeholder
            test_path = target / "test.z64"
            file_size = 1024 * 1024  # 1MB
            
            queue._create_fat_entry_placeholder(test_path, file_size)
            
            if not test_path.exists():
                print_error("Placeholder non créé")
                return False
            
            actual_size = test_path.stat().st_size
            if actual_size != file_size:
                print_error(f"Taille incorrecte: {actual_size} vs {file_size}")
                return False
            
            print_success("Placeholder FAT créé correctement")
            return True
            
    except Exception as e:
        print_error(f"Erreur placeholder: {e}")
        return False

def test_integration():
    """Test 7: Test d'intégration avec joey_manager"""
    print_test("Test d'intégration avec joey_manager...")
    
    try:
        from joey_manager import JoeyN64Manager, STAGED_WRITE_AVAILABLE
        
        if not STAGED_WRITE_AVAILABLE:
            print_warning("Staged write non disponible dans joey_manager")
            return False
        
        manager = JoeyN64Manager()
        
        # Vérifier la config
        if 'use_staged_write' not in manager.config:
            print_error("Option use_staged_write manquante dans config")
            return False
        
        print_success("Intégration joey_manager OK")
        return True
        
    except Exception as e:
        print_error(f"Erreur intégration: {e}")
        return False

def main():
    """Exécuter tous les tests"""
    print()
    print("═" * 60)
    print("  🧪 TESTS DU SYSTÈME STAGED WRITE - JoeyN64 Manager")
    print("═" * 60)
    print()
    
    tests = [
        ("Imports", test_imports),
        ("Watchdog", test_watchdog),
        ("FAT Entry", test_fat_entry),
        ("Staging Queue", test_staging_queue),
        ("Staged Manager", test_staged_manager),
        ("Placeholder FAT", test_placeholder_creation),
        ("Intégration", test_integration),
    ]
    
    results = []
    
    for name, test_func in tests:
        try:
            result = test_func()
            results.append((name, result))
        except Exception as e:
            print_error(f"Exception dans {name}: {e}")
            results.append((name, False))
        print()
    
    # Résumé
    print("═" * 60)
    print("  📊 RÉSUMÉ DES TESTS")
    print("═" * 60)
    
    passed = sum(1 for _, r in results if r)
    total = len(results)
    
    for name, result in results:
        status = "✓ PASS" if result else "✗ FAIL"
        color = Colors.GREEN if result else Colors.RED
        print(f"{color}{status}{Colors.END} - {name}")
    
    print()
    print(f"Total: {passed}/{total} tests réussis")
    
    if passed == total:
        print_success("🎉 Tous les tests sont passés!")
        print()
        print(f"{Colors.BLUE}Le système Staged Write est prêt à l'emploi!{Colors.END}")
        return 0
    else:
        print_error(f"⚠️  {total - passed} test(s) échoué(s)")
        print()
        print(f"{Colors.YELLOW}Vérifiez les erreurs ci-dessus{Colors.END}")
        return 1

if __name__ == '__main__':
    sys.exit(main())
