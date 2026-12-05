import argparse
import json
import os
import requests

from datetime import datetime

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("conf_file", help="The YgoPro lflist conf file to convert")
    parser.add_argument("-y", "--year", type=int, default=datetime.now().year, help="The cutoff year for the card list")
    parser.add_argument("-m", "--map_file", default="YdkIds.txt", help="Path to a text file that maps passwords to card ids")
    parser.add_argument("-n", "--name", default="Custom Regulation", help="The displayed name for the regulation")
    parser.add_argument("-r", "--regulation_id", default=6000)
    parser.add_argument("-o", "--output_file", default="output.json")

    args = parser.parse_args()
    
    lflist_fn = args.conf_file
    year = args.year
    ids_map_fn = args.map_file
    regulation_id = args.regulation_id
    regulation_name = args.name
    out_fn = args.output_file
    
    with open(ids_map_fn, "r") as f:
        content = f.read()
    lines = content.strip().split("\n")
    lines = [line.strip().split(' ') for line in lines]
    # Maps the card passwords from the physical cards to the card ids used in masterduel
    ids_map = {int(card_pwd): int(card_id) for card_pwd, card_id in lines}
    # Maps the card ids used in masterduel to the card passwords from the physical cards
    pwd_map = {int(card_id): int(card_pwd) for card_pwd, card_id in lines}    
    # Query for all cards released in the TCG in or before a given year
    card_info_fn = "Data/CardInfo/{}.json".format(year)
    # Check if we have a cache for that year
    if os.path.exists(card_info_fn):
        # Read the data from the cache
        with open(card_info_fn, 'r') as f:
            card_info_json = json.load(f)
        card_info_data = card_info_json["data"]
    else:
        # Query online database and cache results
        end_date = "{}-12-31".format(year)
        card_info_request = "https://db.ygoprodeck.com/api/v7/cardinfo.php?enddate={}".format(end_date)
        response = requests.get(card_info_request).json()
        os.makedirs("Data/CardInfo/")
        with open(card_info_fn, 'w') as f:
            json.dump(response, f, indent=2)
        card_info_data = response["data"]
    with open(lflist_fn, 'r') as f:
        content = f.read()
    # Properly parse the lflist file
    lines = content.strip().split('\n')
    valid_lines = [line.split(' ')[:2] for line in lines if len(line) > 0 and line[0] != '#' and line[0] != '!' and len(line.split(' ')) >= 2]
    # Maps the card passwords from the physical cards to their status on the limited and forbidden list
    status_map = {int(card_pwd): int(card_status) for card_pwd, card_status in valid_lines}
    current_status_pwds = list(status_map.keys())
    for pwd in current_status_pwds:
        cards = [card for card in card_info_data if card["id"] == pwd or any(card_image["id"] == pwd for card_image in card["card_images"])]
        if len(cards) > 0:
            card = cards[0]
            card_images = card["card_images"]
            for card_image in card_images:
                if card_image["id"] == pwd:
                    continue
                status_map[card_image["id"]] = status_map[pwd]
        elif pwd in ids_map:
            print("WARNING: Card with password {} & card_id {} not found in data.\r\n         Adding anyways, please verify correctness".format(pwd, ids_map[pwd]))
    
    # Construct the Regulation
    regulation = {
        "regulation_id": regulation_id,
        "name": regulation_name,
        "regulation_icon": {
            "icon": "RegulationLogoStandard"
        },
        "require": {
            "r1": [],
            "r2": [],
            "r3": []
        },
        "banlist": {
            "a0": [],
            "a1": [],
            "a2": [],
            "a3": []
        }
    }
    status_labels = ["a0", "a1", "a2", "a3"]
    for card_pwd in status_map:
        if not card_pwd in ids_map:
            print("WARNING: Card with password {} is not in Master Duel. Skipping!".format(card_pwd))
            continue
        card_id = ids_map[card_pwd]
        cached_cards = [card for card in card_info_data if card['id'] == card_pwd or any(card_image["id"] == card_pwd for card_image in card["card_images"])]
        card_status = -1
        if len(cached_cards) > 0 or pwd in ids_map:
            if card_pwd in status_map:
                card_status = status_map[card_pwd]
            else:
                print("WARNING: Card status not found for card with password {}. Assuming unlimited status!".format(card_pwd))
                card_status = 3
        if card_status > 3:
            print("WARNING: Card with password {} has invalid status. Assuming unlimited status!".format(card_pwd))
            card_status = 3
        if card_status >= 0:
            regulation["banlist"][status_labels[card_status]].append(card_id)
    with open(out_fn, 'w') as f:
        json.dump(regulation, f, indent=2)
    
if __name__ == "__main__":
    main()