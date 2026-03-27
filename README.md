# List of the Armenian refugees at Camp Oddo, Marseilles, 1922

Scraper and structured metadata dataset for the **List of the Armenian refugees at Camp Oddo, Marseilles, 1922** from ARAM, as part of the **Open Data Armenia** project.

## About

This repository contains a cleaned and structured version of the Camp Oddo refugee table for research and open data use.

## Source

- Collection: List of the Armenian refugees at Camp Oddo, Marseilles, 1922
- URL: https://webaram.com/en/biblio/identite/camp-oddo

## Output

- camp_oddo_full_fixed.csv
- camp_oddo_full_fixed.jsonl

## Columns

- serial_number
- last_name
- first_name
- age
- birth_place
- job
- gender
- arrival_date
- release_date

## Notes

- dates normalized where possible
- incomplete values preserved conservatively
- dataset follows original table structure

## Run

pip install -r requirements.txt  
python main.py  

## Rights

All rights belong to their respective owners and source institutions.
This repository is part of Open Data Armenia.
