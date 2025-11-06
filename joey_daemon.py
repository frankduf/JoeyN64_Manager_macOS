#!/usr/bin/env python3
"""
JoeyN64 Auto-Clean Daemon
Service d'arrière-plan qui surveille le montage du JoeyN64 et nettoie
automatiquement les métadonnées Apple.
"""

import os
import sys
import time
import subprocess
import logging
from pathlib import Path
from datetime import datetime

# Importer notre manager
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from joey_manager import JoeyN64Manager


class JoeyDaemon:
    def __init__(self):
        self.manager = JoeyN64Manager()
        self.check_interval = 5  # secondes
        self.last_joey_path = None
        self.running = True
        
        # Configuration du logging spécifique au daemon
        log_file = os.path.expanduser('~/Library/Logs/joey_daemon.log')
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler(log_file),
                logging.StreamHandler()
            ]
        )
        
        logging.info("JoeyN64 Auto-Clean Daemon démarré")
    
    def on_joey_mounted(self, joey_path):
        """Callback quand le JoeyN64 est monté"""
        logging.info(f"JoeyN64 détecté: {joey_path}")
        
        # Attendre un peu que le montage soit complété
        time.sleep(2)
        
        # Nettoyer automatiquement
        if self.manager.config.get('auto_clean', True):
            logging.info("Nettoyage automatique des métadonnées...")
            try:
                cleaned = self.manager.clean_metadata(joey_path)
                if cleaned:
                    logging.info(f"{len(cleaned)} fichier(s) nettoyé(s)")
                    self.send_notification(
                        "JoeyN64 Manager",
                        f"Nettoyage automatique: {len(cleaned)} fichier(s) supprimé(s)"
                    )
            except Exception as e:
                logging.error(f"Erreur lors du nettoyage: {e}")
        
        # Sauvegarder automatiquement si activé
        if self.manager.config.get('auto_backup', False):
            logging.info("Sauvegarde automatique des saves...")
            try:
                files, backup_path = self.manager.backup_saves(joey_path)
                if files:
                    logging.info(f"{len(files)} save(s) sauvegardé(s)")
            except Exception as e:
                logging.error(f"Erreur lors de la sauvegarde: {e}")
    
    def on_joey_unmounted(self):
        """Callback quand le JoeyN64 est démonté"""
        logging.info("JoeyN64 déconnecté")
    
    def send_notification(self, title, message):
        """Envoyer une notification macOS"""
        try:
            script = f'''
            display notification "{message}" with title "{title}"
            '''
            subprocess.run(['osascript', '-e', script], check=False)
        except Exception as e:
            logging.debug(f"Erreur lors de l'envoi de la notification: {e}")
    
    def watch_for_metadata(self, joey_path):
        """Surveiller et nettoyer les métadonnées en continu"""
        while self.running and self.last_joey_path == joey_path:
            try:
                # Vérifier si le Joey est toujours monté
                if not Path(joey_path).exists():
                    logging.info("JoeyN64 n'est plus monté")
                    break
                
                # Nettoyer les métadonnées
                cleaned = self.manager.clean_metadata(joey_path)
                if cleaned:
                    logging.info(f"Nettoyage en continu: {len(cleaned)} fichier(s)")
                
                # Attendre avant la prochaine vérification
                time.sleep(self.check_interval)
                
            except Exception as e:
                logging.error(f"Erreur dans la surveillance: {e}")
                time.sleep(self.check_interval)
    
    def run(self):
        """Boucle principale du daemon"""
        logging.info("Démarrage de la surveillance...")
        
        try:
            while self.running:
                joey = self.manager.find_joey_device()
                
                # JoeyN64 vient d'être monté
                if joey and joey != self.last_joey_path:
                    self.last_joey_path = joey
                    self.on_joey_mounted(joey)
                    
                    # Démarrer la surveillance continue
                    if self.manager.config.get('continuous_clean', False):
                        self.watch_for_metadata(joey)
                
                # JoeyN64 vient d'être démonté
                elif not joey and self.last_joey_path:
                    self.on_joey_unmounted()
                    self.last_joey_path = None
                
                time.sleep(self.check_interval)
                
        except KeyboardInterrupt:
            logging.info("Arrêt du daemon...")
            self.running = False
        except Exception as e:
            logging.error(f"Erreur fatale: {e}")
            raise
    
    def stop(self):
        """Arrêter le daemon"""
        self.running = False


def main():
    """Point d'entrée principal"""
    daemon = JoeyDaemon()
    
    try:
        daemon.run()
    except KeyboardInterrupt:
        print("\nArrêt du daemon...")
    except Exception as e:
        logging.error(f"Erreur: {e}")
        sys.exit(1)


if __name__ == '__main__':
    main()
