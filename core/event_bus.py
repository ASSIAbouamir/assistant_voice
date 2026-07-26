import threading
import traceback

class EventBus:
    """
    A lightweight, thread-safe Event Bus implementation (Publish-Subscribe model)
    to facilitate communication between different Guardian AI agents.
    """
    def __init__(self):
        self._listeners = {}
        self._lock = threading.Lock()

    def subscribe(self, event_type: str, callback):
        """
        Subscribe a callback function to a specific event type.
        Callback signature should be: callback(event_type, data)
        """
        with self._lock:
            if event_type not in self._listeners:
                self._listeners[event_type] = []
            if callback not in self._listeners[event_type]:
                self._listeners[event_type].append(callback)

    def unsubscribe(self, event_type: str, callback):
        """Unsubscribe a callback from an event type."""
        with self._lock:
            if event_type in self._listeners and callback in self._listeners[event_type]:
                self._listeners[event_type].remove(callback)

    def publish(self, event_type: str, data: dict = None):
        """
        Publish an event to all subscribers of the given event type.
        Execution runs sequentially inside the publisher's thread to ensure ordering,
        with exception protection.
        """
        if data is None:
            data = {}
            
        with self._lock:
            callbacks = list(self._listeners.get(event_type, []))
            # Also notify wildcard subscribers
            wildcard_callbacks = list(self._listeners.get("*", []))

        # Notify specific listeners
        for cb in callbacks:
            try:
                cb(event_type, data)
            except Exception as e:
                print(f"[EventBus] Error executing subscriber: {e}")
                traceback.print_exc()

        # Notify wildcard listeners
        for cb in wildcard_callbacks:
            try:
                cb(event_type, data)
            except Exception as e:
                print(f"[EventBus] Error executing wildcard subscriber: {e}")
                traceback.print_exc()

# Create a singleton/global Event Bus instance for ease of importing across files
global_event_bus = EventBus()
