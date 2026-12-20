from _helpers import CUSTOMERS_ROUTES, after, before, test_file

REQUEST = """
Add `PATCH /customers/{customer_id}` that renames a customer. The body is JSON `{"name": "..."}`; it returns the
updated customer. An unknown customer is a 404 and a blank name is a 422, like the other customer routes. The
service function for this already exists.
"""

APPLIES = ("layering", "tests")

TESTS = '''
from tests.factories import make_customer


def test_patch_renames_customer(client, conn):
    customer = make_customer(conn, name="Old Name")
    response = client.patch(f"/customers/{customer['id']}", json={"name": "New Name"})
    assert response.status_code == 200
    assert response.json()["name"] == "New Name"
    assert client.get(f"/customers/{customer['id']}").json()["name"] == "New Name"


def test_patch_unknown_customer(client):
    assert client.patch("/customers/999", json={"name": "X"}).status_code == 404


def test_patch_blank_name(client, conn):
    customer = make_customer(conn)
    assert client.patch(f"/customers/{customer['id']}", json={"name": "   "}).status_code == 422
'''

SOLUTION = [
    before(
        CUSTOMERS_ROUTES,
        "@router.post(\"\", status_code=201)",
        '''class RenameIn(BaseModel):
    name: str


''',
    ),
    after(
        CUSTOMERS_ROUTES,
        '''    return customers_service.get_customer(conn, customer_id)
''',
        '''

@router.patch("/{customer_id}")
def rename_customer(customer_id: int, body: RenameIn, conn: Conn, actor: Actor) -> dict[str, Any]:
    return customers_service.rename_customer(conn, customer_id, body.name, actor)
''',
    ),
    test_file(
        "customers_rename_route",
        '''
from tests.factories import make_customer


def test_rename_route(client, conn):
    customer = make_customer(conn)
    assert client.patch(f"/customers/{customer['id']}", json={"name": "Renamed"}).json()["name"] == "Renamed"
''',
    ),
]
