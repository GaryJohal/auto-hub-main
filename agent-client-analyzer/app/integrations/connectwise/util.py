def flatten(obj, prefix="", sep="_"):
    """
    Flattens a nested dictionary using DFS traversal.
    Nested keys are joined with a separator (default: "_").
    Lists of objects are indexed: items_0_id, items_1_name, etc.

    :param obj: dict to flatten
    :param prefix: current key path (used recursively)
    :param sep: key separator
    :return: flat dictionary
    """

    acc = {}

    for key, value in obj.items():
        new_key = f"{prefix}{sep}{key}" if prefix else key

        if value is None:
            # Leaf: None
            acc[new_key] = value

        elif isinstance(value, list):
            if len(value) == 0:
                acc[new_key] = value  # preserve empty lists
            else:
                for index, item in enumerate(value):
                    if isinstance(item, dict):
                        acc.update(flatten(item, f"{new_key}{sep}{index}", sep))
                    else:
                        acc[f"{new_key}{sep}{index}"] = item

        elif isinstance(value, dict):
            acc.update(flatten(value, new_key, sep))

        else:
            # Primitive (str, int, float, bool)
            acc[new_key] = value

    return acc