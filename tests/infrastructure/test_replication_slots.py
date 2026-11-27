
from conftest import connect_database


def test_users_replication_slot_is_active():
    with connect_database("USERS", "users-db-primary") as connection:
        rows = connection.execute(
            """
            SELECT slot_name, slot_type, active
            FROM pg_replication_slots
            WHERE slot_name = 'users_standby_slot'
            """
        ).fetchall()

    assert len(rows) == 1
    assert rows[0][1] == "physical"
    assert rows[0][2] is True


def test_all_catalogue_replication_slots_are_active():
    expected = {
        "catalogue_replica_a_slot",
        "catalogue_replica_b_slot",
        "catalogue_replica_c_slot",
    }

    with connect_database("CATALOGUE", "catalogue-db-primary") as connection:
        rows = connection.execute(
            """
            SELECT slot_name, slot_type, active
            FROM pg_replication_slots
            """
        ).fetchall()

    actual = {row[0] for row in rows}

    assert actual == expected

    for slot_name, slot_type, active in rows:
        assert slot_type == "physical", slot_name
        assert active is True, slot_name
