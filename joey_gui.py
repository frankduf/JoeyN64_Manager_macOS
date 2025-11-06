#!/usr/bin/env python3
"""
JoeyN64 Manager GUI pour macOS
Interface graphique pour gérer le JoeyN64
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
import threading
import queue
from pathlib import Path
import sys
import os

# Importer notre manager
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from joey_manager import JoeyN64Manager


class JoeyGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("JoeyN64 Manager")
        self.root.geometry("700x600")
        
        self.manager = JoeyN64Manager()
        self.joey_path = None
        self.log_queue = queue.Queue()
        
        self.setup_ui()
        self.start_log_monitor()
        self.check_joey_status()
    
    def setup_ui(self):
        """Configurer l'interface utilisateur"""
        # Style
        style = ttk.Style()
        style.theme_use('aqua')
        
        # Frame principal
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(0, weight=1)
        
        # Status du JoeyN64
        status_frame = ttk.LabelFrame(main_frame, text="Status JoeyN64", padding="10")
        status_frame.grid(row=0, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        status_frame.columnconfigure(1, weight=1)
        
        ttk.Label(status_frame, text="État:").grid(row=0, column=0, sticky=tk.W)
        self.status_label = ttk.Label(status_frame, text="Non détecté", foreground="red")
        self.status_label.grid(row=0, column=1, sticky=tk.W, padx=(5, 0))
        
        ttk.Label(status_frame, text="Chemin:").grid(row=1, column=0, sticky=tk.W)
        self.path_label = ttk.Label(status_frame, text="-")
        self.path_label.grid(row=1, column=1, sticky=tk.W, padx=(5, 0))
        
        self.refresh_btn = ttk.Button(status_frame, text="🔄 Rafraîchir", command=self.check_joey_status)
        self.refresh_btn.grid(row=0, column=2, rowspan=2, padx=(10, 0))
        
        # Actions rapides
        actions_frame = ttk.LabelFrame(main_frame, text="Actions Rapides", padding="10")
        actions_frame.grid(row=1, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        actions_frame.columnconfigure(0, weight=1)
        actions_frame.columnconfigure(1, weight=1)
        
        self.clean_btn = ttk.Button(actions_frame, text="🧹 Nettoyer Métadonnées", 
                                    command=self.clean_metadata, state=tk.DISABLED)
        self.clean_btn.grid(row=0, column=0, sticky=(tk.W, tk.E), padx=(0, 5))
        
        self.remount_btn = ttk.Button(actions_frame, text="🔄 Remonter Proprement", 
                                      command=self.remount_clean, state=tk.DISABLED)
        self.remount_btn.grid(row=0, column=1, sticky=(tk.W, tk.E), padx=(5, 0))
        
        self.backup_btn = ttk.Button(actions_frame, text="💾 Sauvegarder Saves", 
                                     command=self.backup_saves, state=tk.DISABLED)
        self.backup_btn.grid(row=1, column=0, sticky=(tk.W, tk.E), pady=(5, 0), padx=(0, 5))
        
        self.open_folder_btn = ttk.Button(actions_frame, text="📁 Ouvrir Dossier", 
                                          command=self.open_joey_folder, state=tk.DISABLED)
        self.open_folder_btn.grid(row=1, column=1, sticky=(tk.W, tk.E), pady=(5, 0), padx=(5, 0))
        
        # Transfert de ROM
        transfer_frame = ttk.LabelFrame(main_frame, text="Transfert de ROM", padding="10")
        transfer_frame.grid(row=2, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        transfer_frame.columnconfigure(1, weight=1)
        
        ttk.Label(transfer_frame, text="ROM:").grid(row=0, column=0, sticky=tk.W)
        self.rom_path_var = tk.StringVar()
        rom_entry = ttk.Entry(transfer_frame, textvariable=self.rom_path_var)
        rom_entry.grid(row=0, column=1, sticky=(tk.W, tk.E), padx=(5, 5))
        
        self.browse_btn = ttk.Button(transfer_frame, text="Parcourir...", command=self.browse_rom)
        self.browse_btn.grid(row=0, column=2)
        
        self.transfer_btn = ttk.Button(transfer_frame, text="▶ Transférer", 
                                       command=self.transfer_rom, state=tk.DISABLED)
        self.transfer_btn.grid(row=1, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=(10, 0))
        
        # Options
        options_frame = ttk.LabelFrame(main_frame, text="Options", padding="10")
        options_frame.grid(row=3, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        
        self.auto_clean_var = tk.BooleanVar(value=self.manager.config['auto_clean'])
        self.auto_backup_var = tk.BooleanVar(value=self.manager.config['auto_backup'])
        
        ttk.Checkbutton(options_frame, text="Nettoyage automatique", 
                       variable=self.auto_clean_var, 
                       command=self.update_config).grid(row=0, column=0, sticky=tk.W)
        
        ttk.Checkbutton(options_frame, text="Sauvegarde automatique", 
                       variable=self.auto_backup_var, 
                       command=self.update_config).grid(row=1, column=0, sticky=tk.W)
        
        # Log
        log_frame = ttk.LabelFrame(main_frame, text="Journal", padding="10")
        log_frame.grid(row=4, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), pady=(0, 10))
        log_frame.columnconfigure(0, weight=1)
        log_frame.rowconfigure(0, weight=1)
        
        main_frame.rowconfigure(4, weight=1)
        
        self.log_text = scrolledtext.ScrolledText(log_frame, height=10, state=tk.DISABLED)
        self.log_text.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # Boutons du bas
        bottom_frame = ttk.Frame(main_frame)
        bottom_frame.grid(row=5, column=0, sticky=(tk.W, tk.E))
        
        ttk.Button(bottom_frame, text="Effacer Journal", 
                  command=self.clear_log).pack(side=tk.LEFT)
        
        ttk.Button(bottom_frame, text="À propos", 
                  command=self.show_about).pack(side=tk.RIGHT)
    
    def log(self, message, level="INFO"):
        """Ajouter un message au journal"""
        self.log_queue.put((message, level))
    
    def start_log_monitor(self):
        """Démarrer la surveillance des logs"""
        def monitor():
            try:
                while True:
                    message, level = self.log_queue.get(timeout=0.1)
                    self.log_text.config(state=tk.NORMAL)
                    
                    # Couleur selon le niveau
                    if level == "ERROR":
                        tag = "error"
                        self.log_text.tag_config(tag, foreground="red")
                    elif level == "SUCCESS":
                        tag = "success"
                        self.log_text.tag_config(tag, foreground="green")
                    else:
                        tag = "info"
                        self.log_text.tag_config(tag, foreground="black")
                    
                    self.log_text.insert(tk.END, f"{message}\n", tag)
                    self.log_text.see(tk.END)
                    self.log_text.config(state=tk.DISABLED)
            except queue.Empty:
                pass
            finally:
                self.root.after(100, monitor)
        
        monitor()
    
    def clear_log(self):
        """Effacer le journal"""
        self.log_text.config(state=tk.NORMAL)
        self.log_text.delete(1.0, tk.END)
        self.log_text.config(state=tk.DISABLED)
    
    def check_joey_status(self):
        """Vérifier l'état du JoeyN64"""
        self.log("🔍 Recherche du JoeyN64...")
        
        def check():
            joey = self.manager.find_joey_device()
            
            def update_ui():
                if joey:
                    self.joey_path = joey
                    self.status_label.config(text="✓ Connecté", foreground="green")
                    self.path_label.config(text=str(joey))
                    self.log(f"✓ JoeyN64 trouvé: {joey}", "SUCCESS")
                    
                    # Activer les boutons
                    self.clean_btn.config(state=tk.NORMAL)
                    self.remount_btn.config(state=tk.NORMAL)
                    self.backup_btn.config(state=tk.NORMAL)
                    self.open_folder_btn.config(state=tk.NORMAL)
                    self.transfer_btn.config(state=tk.NORMAL if self.rom_path_var.get() else tk.DISABLED)
                else:
                    self.joey_path = None
                    self.status_label.config(text="✗ Non détecté", foreground="red")
                    self.path_label.config(text="-")
                    self.log("✗ JoeyN64 non trouvé", "ERROR")
                    
                    # Désactiver les boutons
                    self.clean_btn.config(state=tk.DISABLED)
                    self.remount_btn.config(state=tk.DISABLED)
                    self.backup_btn.config(state=tk.DISABLED)
                    self.open_folder_btn.config(state=tk.DISABLED)
                    self.transfer_btn.config(state=tk.DISABLED)
            
            self.root.after(0, update_ui)
        
        threading.Thread(target=check, daemon=True).start()
    
    def clean_metadata(self):
        """Nettoyer les métadonnées"""
        if not self.joey_path:
            return
        
        self.log("🧹 Nettoyage des métadonnées...")
        
        def clean():
            cleaned = self.manager.clean_metadata(self.joey_path)
            
            def update_ui():
                if cleaned:
                    self.log(f"✓ {len(cleaned)} fichier(s) nettoyé(s)", "SUCCESS")
                    messagebox.showinfo("Succès", f"{len(cleaned)} fichier(s) nettoyé(s)")
                else:
                    self.log("✓ Aucune métadonnée à nettoyer", "SUCCESS")
                    messagebox.showinfo("Info", "Aucune métadonnée à nettoyer")
            
            self.root.after(0, update_ui)
        
        threading.Thread(target=clean, daemon=True).start()
    
    def remount_clean(self):
        """Remonter proprement le JoeyN64"""
        if not self.joey_path:
            return
        
        response = messagebox.askyesno(
            "Confirmation",
            "Cette opération va démonter puis remonter le JoeyN64.\n"
            "Assurez-vous qu'aucun fichier n'est en cours d'utilisation.\n\n"
            "Continuer?"
        )
        
        if not response:
            return
        
        self.log("🔄 Remontage propre du JoeyN64...")
        
        def remount():
            success = self.manager.remount_clean()
            
            def update_ui():
                if success:
                    self.log("✓ Remontage réussi", "SUCCESS")
                    messagebox.showinfo("Succès", "JoeyN64 remonté proprement")
                    self.check_joey_status()
                else:
                    self.log("✗ Échec du remontage", "ERROR")
                    messagebox.showerror("Erreur", "Échec du remontage. Vérifiez les logs.")
            
            self.root.after(0, update_ui)
        
        threading.Thread(target=remount, daemon=True).start()
    
    def backup_saves(self):
        """Sauvegarder les saves"""
        if not self.joey_path:
            return
        
        self.log("💾 Sauvegarde des saves...")
        
        def backup():
            files, backup_path = self.manager.backup_saves(self.joey_path)
            
            def update_ui():
                if files:
                    self.log(f"✓ {len(files)} fichier(s) sauvegardé(s)", "SUCCESS")
                    messagebox.showinfo("Succès", 
                                      f"{len(files)} fichier(s) sauvegardé(s) dans:\n{backup_path}")
                else:
                    self.log("⚠ Aucun fichier de sauvegarde trouvé", "INFO")
                    messagebox.showinfo("Info", "Aucun fichier de sauvegarde trouvé")
            
            self.root.after(0, update_ui)
        
        threading.Thread(target=backup, daemon=True).start()
    
    def open_joey_folder(self):
        """Ouvrir le dossier JoeyN64 dans Finder"""
        if not self.joey_path:
            return
        
        import subprocess
        subprocess.run(['open', str(self.joey_path)])
    
    def browse_rom(self):
        """Parcourir pour sélectionner une ROM"""
        filename = filedialog.askopenfilename(
            title="Sélectionner une ROM N64",
            filetypes=[
                ("ROM N64", "*.n64 *.z64 *.v64"),
                ("Tous les fichiers", "*.*")
            ]
        )
        
        if filename:
            self.rom_path_var.set(filename)
            if self.joey_path:
                self.transfer_btn.config(state=tk.NORMAL)
    
    def transfer_rom(self):
        """Transférer la ROM vers le JoeyN64"""
        if not self.joey_path or not self.rom_path_var.get():
            return
        
        rom_path = self.rom_path_var.get()
        
        self.log(f"▶ Transfert de {Path(rom_path).name}...")
        self.transfer_btn.config(state=tk.DISABLED)
        
        def transfer():
            success = self.manager.transfer_rom(
                rom_path, 
                self.joey_path, 
                clean_before=self.auto_clean_var.get()
            )
            
            def update_ui():
                if success:
                    self.log("✓ Transfert réussi!", "SUCCESS")
                    messagebox.showinfo("Succès", "ROM transférée avec succès!")
                else:
                    self.log("✗ Échec du transfert", "ERROR")
                    messagebox.showerror("Erreur", "Échec du transfert. Vérifiez les logs.")
                
                if self.joey_path and self.rom_path_var.get():
                    self.transfer_btn.config(state=tk.NORMAL)
            
            self.root.after(0, update_ui)
        
        threading.Thread(target=transfer, daemon=True).start()
    
    def update_config(self):
        """Mettre à jour la configuration"""
        self.manager.config['auto_clean'] = self.auto_clean_var.get()
        self.manager.config['auto_backup'] = self.auto_backup_var.get()
        self.manager.save_config()
    
    def show_about(self):
        """Afficher la boîte À propos"""
        messagebox.showinfo(
            "À propos",
            "JoeyN64 Manager pour macOS\n\n"
            "Middleware pour gérer proprement le JoeyN64 sur macOS,\n"
            "en évitant la pollution des métadonnées Apple.\n\n"
            "Version 1.0\n"
            "© 2025"
        )


def main():
    root = tk.Tk()
    app = JoeyGUI(root)
    root.mainloop()


if __name__ == '__main__':
    main()
