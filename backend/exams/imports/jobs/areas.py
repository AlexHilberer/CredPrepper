def merged_areas(existing, names):
    """The areas a replace load ends with: the file's names in the file's order, keeping the id of an exam
    area with the same name and giving new names new ids.
    """
    by_name = {area["name"].casefold(): area["id"] for area in existing}
    next_id = max([area["id"] for area in existing], default=0) + 1
    merged = []
    for position, name in enumerate(names, 1):
        area_id = by_name.get(name.casefold())
        if area_id is None:
            area_id, next_id = next_id, next_id + 1
        merged.append({"id": area_id, "name": name, "position": position})
    return merged
