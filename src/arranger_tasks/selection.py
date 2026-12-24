"""Parse explicit comma-separated task selections."""


def csv_names(value):
    if value is None:
        return ()
    names = tuple(dict.fromkeys(part.strip() for part in value.split(",")))
    if "" in names:
        raise ValueError("Empty Kubernetes selection.")
    return names
