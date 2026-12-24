"""Two invented integration checks. Public descriptions specify behavior only."""
from .core import Task


def composite_samples():
    ledger = Task("ledger", "多币种收支核对", "text", dict(
        task_description=(
            "The first line lists space-separated currency rates CODE=R where R is a positive "
            "integer number of credits per unit. Remaining lines have fields transaction_id "
            "account currency amount. An amount is a signed integer or VOID. Only the last "
            "occurrence of a transaction_id matters. Discard it entirely if marked VOID. "
            "Merge account names ignoring ASCII case. Net each surviving account's transactions "
            "in credits, ignoring accounts whose net is zero. Order the remaining accounts by "
            "decreasing absolute net, breaking ties alphabetically. Compute the grand net."),
        inputs={"ledger": "A rate line followed by zero or more valid records, one per line."},
        expected_output=("Return only lowercase name=net pairs joined by semicolons with no spaces, "
                         "then a vertical bar and the grand net. Use no plus signs. With no surviving "
                         "accounts return the bar followed by zero.")))
    routes = Task("routes", "运输清单与最短路径", "python", dict(
        task_description=(
            "Calculate the per-customer invoice for a delivery network. Roads are triples "
            "(start, end, minutes) with string names and positive integer weights. They are "
            "undirected and may be parallel. A shipment is a pipe-separated string of four "
            "fields: customer, origin, destination, and weight. Ignore a shipment if its field "
            "count is wrong or its weight is not a positive ASCII integer followed by g or kg. "
            "Strip outer whitespace on fields, merge customer names case-insensitively in lowercase, "
            "but preserve case in road names. A valid shipment costs the shortest travel time "
            "multiplied by the weight in kilograms rounded up, plus 3. The same origin and "
            "destination always have distance zero. Count unreachable shipments separately "
            "for each customer with no charge. Discount the total charge by 10 percent, "
            "rounded down to integer credits after discount, for customers with three or more "
            "reachable deliveries. Do not mutate the inputs."),
        function_header="def invoices(roads, shipments):",
        expected_output=("Return a list of tuples (lowercase_customer, final_charge, unreachable_count) "
                         "in alphabetical customer order. Include all customers with valid shipments."),
        module_preamble=""))
    checks = {
        "ledger": [
            dict(args=["USD=3 EUR=2\na Leo USD 7\nb maya EUR -4\na Leo USD 2\nc LEO EUR 1"], expected="leo=8;maya=-8|0"),
            dict(args=["X=2\na tom X 1\na tom X VOID"], expected="|0"),
        ],
        "routes": [
            dict(args=[[("A","B",3),("A","B",5),("B","C",2),("A","C",10)],
                       [" Jay |A|C|1001g", "JAY|C|B|2kg", "jay|A|A|1g", "Jay|A|D|2g",
                        "Ann|D|C|8kg", "Ty|A|C|0g", "not|four"]],
                 expected=[("ann",0,1),("jay",20,1)], preserve_args=True),
            dict(args=[[],["Z|X|X|1kg", "K|X|X|0kg", "A|X|X|1.5kg", "Z|X|Y|1g"]],
                 expected=[("z",3,1)], preserve_args=True),
            dict(args=[[],[]], expected=[], preserve_args=True),
        ],
    }
    return [ledger, routes], checks
