import yaml
import json

with open("sla_configs.yml", "r") as file:
    config = yaml.load(file, Loader=yaml.FullLoader)

config_json = json.dumps(config, indent=4)

