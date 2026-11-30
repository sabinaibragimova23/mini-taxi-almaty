"""pytest settings: the tests never call the weather service on the internet."""
import os

os.environ.setdefault("WEATHER_AUTO", "0")
os.environ.setdefault("ROUTING_AUTO", "0")   # tests never call the routing service
