"""
Plugin Loader System
Dynamically loads plugins from the plugins/ directory
"""
import os
import importlib.util
import logging

logger = logging.getLogger(__name__)

class PluginInfo:
    """Information about a loaded plugin."""
    
    def __init__(self, name, module, path):
        self.name = name
        self.module = module
        self.path = path
        self.actions = {}
        
        # Scan for callable actions
        if hasattr(module, 'register_actions'):
            try:
                self.actions = module.register_actions()
            except Exception as e:
                logger.error(f"Error registering actions for {name}: {e}")
        
        # Also find any function not starting with _
        for attr_name in dir(module):
            if not attr_name.startswith('_'):
                attr = getattr(module, attr_name)
                if callable(attr) and not attr_name.startswith('register'):
                    self.actions[attr_name] = attr

class PluginLoader:
    """Dynamic plugin loader."""
    
    def __init__(self, plugin_dir=None):
        self.plugin_dir = plugin_dir or os.path.join(os.path.dirname(os.path.dirname(__file__)), "plugins")
        self.plugins = {}
        self._loaded = False
    
    def discover_plugins(self):
        """Discover all available plugin files."""
        if not os.path.exists(self.plugin_dir):
            logger.warning(f"Plugin directory not found: {self.plugin_dir}")
            return []
        
        plugin_files = []
        for f in os.listdir(self.plugin_dir):
            if f.endswith('.py') and not f.startswith('_') and f != 'plugin_loader.py':
                plugin_files.append(f)
        
        logger.info(f"Discovered {len(plugin_files)} plugins: {plugin_files}")
        return plugin_files
    
    def load_plugin(self, plugin_file):
        """Load a single plugin file."""
        plugin_path = os.path.join(self.plugin_dir, plugin_file)
        plugin_name = os.path.splitext(plugin_file)[0]
        
        try:
            spec = importlib.util.spec_from_file_location(plugin_name, plugin_path)
            if spec and spec.loader:
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                
                info = PluginInfo(plugin_name, module, plugin_path)
                self.plugins[plugin_name] = info
                logger.info(f"Loaded plugin: {plugin_name}")
                return info
        except Exception as e:
            logger.error(f"Failed to load plugin {plugin_file}: {e}")
        
        return None
    
    def load_all(self):
        """Load all discovered plugins."""
        plugin_files = self.discover_plugins()
        for pf in plugin_files:
            self.load_plugin(pf)
        self._loaded = True
        logger.info(f"Loaded {len(self.plugins)} plugins")
        return self.plugins
    
    def get_plugin(self, name):
        """Get a loaded plugin by name."""
        return self.plugins.get(name)
    
    def get_all_actions(self):
        """Get all actions from all plugins."""
        actions = {}
        for name, info in self.plugins.items():
            for action_name, action_func in info.actions.items():
                full_name = f"{name}.{action_name}"
                actions[full_name] = action_func
        return actions
    
    def run_action(self, plugin_name, action_name, *args, **kwargs):
        """Run a specific action from a plugin."""
        plugin = self.get_plugin(plugin_name)
        if not plugin:
            logger.error(f"Plugin not found: {plugin_name}")
            return None
        
        action = plugin.actions.get(action_name)
        if not action:
            logger.error(f"Action '{action_name}' not found in plugin '{plugin_name}'")
            return None
        
        try:
            return action(*args, **kwargs)
        except Exception as e:
            logger.error(f"Error running {plugin_name}.{action_name}: {e}")
            return None
