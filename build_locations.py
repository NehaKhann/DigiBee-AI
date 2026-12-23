"""Optional maintainer tool. Build the bundled country index from GeoNames."""
from collections import defaultdict
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import json
import sys


def build(folder):
    def divisions(file):
        return {r[0]: (r[1],r[3]) for r in
                (line.split("\t") for line in (folder/file).read_text(encoding="utf8").splitlines()) if len(r)>=4}
    states=divisions("admin1CodesASCII.txt")
    counties=divisions("admin2Codes.txt")
    places=defaultdict(list)
    for code,(name,identifier) in states.items():
        if identifier.isdigit():
            places[code.split(".")[0]].append([identifier,name,"","",None,None])
    with ZipFile(folder/"cities500.zip") as source:
        for line in source.open("cities500.txt"):
            r=line.decode().split("\t")
            country=r[8]
            state=country+"."+r[10]
            county=state+"."+r[11]
            places[country].append([r[0],r[1],states.get(state,("",""))[0],
                                    counties.get(county,("",""))[0],float(r[4]),float(r[5])])
    with ZipFile("locations.zip","w",compression=ZIP_DEFLATED,compresslevel=9) as bundle:
        for country,records in sorted(places.items()):
            bundle.writestr(country+".json",json.dumps(records,ensure_ascii=False,separators=(",",":")))
    print(len(places),"country codes",sum(map(len,places.values())),"records")


if __name__=="__main__":
    build(Path(sys.argv[1]))
