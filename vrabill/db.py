import pathlib
import sqlite3


class DB:
    def __init__(self, config) -> None:
        pwd = config["setting"]["DB_create_location"]
        self.dbname = f"{pwd}/files.db"
        self.dbcheck = pathlib.Path(self.dbname).is_file()
        self.conn = sqlite3.connect(self.dbname)
        self.cur = self.conn.cursor()
        if not self.dbcheck:
            self._createtable()

    def _createtable(self):
        """
        Table "processed" creation
        """
        self.cur.execute(
            """CREATE TABLE processed (
            filename text,
            state integer
            )"""
        )

    def insertfile(self, filename: str, state: int):
        """Insert operation in the "processed" tabel

        Args:
            filename (str): file name which has been processed
            state (int): flag the file read
        """
        with self.conn:
            self.cur.execute(
                "INSERT INTO processed VALUES (:file, :state)",
                {"file": filename, "state": state},
            )

    def updatefile(self, filename, state):
        """Update operation in the "processed" tabel

        Args:
            filename (str): file name which has been processed
            state (int): flag the file read
        """
        with self.conn:
            self.cur.execute(
                """UPDATE processed SET state = :state WHERE filename = :file""",
                {"file": filename, "state": state},
            )

    def removefile(self, filename):
        """To delete the object from "processed" tabel

        Args:
            filename (str): The file name need to removed from "processed" tabel
        """
        with self.conn:
            self.cur.execute(
                "DELETE from processed WHERE filename = :file ", {"file": filename}
            )

    def getfile(self, filename):
        """To fetch the object from "processed" tabel

        Args:
            filename (str): The file name need to fetch form "processed" tabel
        """
        self.cur.execute(
            "SELECT * FROM processed WHERE filename = :file", {"file": filename}
        )
        return self.cur.fetchall()

    def getallfileprocessed(self):
        """to fetch all the files which are processed

        Returns:
            str: the files processed
        """
        self.cur.execute("SELECT * FROM processed")
        return self.cur.fetchall()

    def dbclose(self):
        """To close the connection with the DB"""
        self.conn.close()
