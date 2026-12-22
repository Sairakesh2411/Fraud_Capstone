import os

from fraudcapstone.mcp_adapter import create_readonly_mcp_server

if __name__ == "__main__":
    server = create_readonly_mcp_server(
        db_path=os.getenv("FRAUDCAPSTONE_DB_PATH", "./fraudcapstone.db"),
        policy_dir=os.getenv("FRAUDCAPSTONE_POLICY_DIR", "./data/policies"),
    )
    server.run(transport="stdio")
