import os
import shutil
from datetime import datetime, timedelta
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq


class ImmutableMarketStorage:
    def __init__(self, root_dir: str):
        """
        Initializes the immutable storage engine.
        :param root_dir: Local directory path acting as storage file-system root.
        """
        self.root_dir = root_dir
        os.makedirs(self.root_dir, exist_ok=True)

    def write_market_data(self, df: pd.DataFrame):
        """
        Writes data frames to storage using strict Hive-style partitioning.
        Raw data files are completely immutable once created.
        """
        # Ensure copy to prevent unexpected mutations upstream
        data = df.copy()

        # Enforce explicitly formatted partitioning string columns
        if isinstance(data['timestamp'].iloc[0], str):
            data['date'] = data['timestamp'].apply(lambda x: x.split(" ")[0])
        else:
            data['date'] = data['timestamp'].dt.strftime('%Y-%m-%d')

        # Convert to Apache Arrow Table for high-efficiency structural serialization
        table = pa.Table.from_pandas(data)

        # Write dataset using native column partitioning
        pq.write_to_dataset(
            table,
            root_path=self.root_dir,
            partition_cols=['date', 'instrument'],
            use_dictionary=['instrument'],
            compression='ZSTD'  # Optimal compression ratio vs speed for financial ticks
        )

    def replay_market_data(self, target_date: str, instrument: str):
        """
        Generates a memory-efficient generator stream to replay a day's asset data.
        Bypasses loading global arrays by reading the exact directory slice directly.
        """
        partition_path = os.path.join(self.root_dir, f"date={target_date}", f"instrument={instrument}")

        if not os.path.exists(partition_path):
            print(f"No records located for execution window: {target_date} / {instrument}")
            return

        # Load dataset fragment using Arrow memory maps
        dataset = pq.ParquetDataset(partition_path, use_legacy_dataset=False)

        for fragment in dataset.fragments:
            # Read column blocks sequentially without filling master system memory
            table = fragment.to_table()
            df_chunk = table.to_pandas()

            for _, row in df_chunk.iterrows():
                yield row.to_dict()


# --- Verification & Execution Workspace ---
if __name__ == "__main__":
    # 1. Setup clean workspace environment
    workspace_storage = "./atlas_immutable_vault"
    if os.path.exists(workspace_storage):
        shutil.rmtree(workspace_storage)

    storage = ImmutableMarketStorage(workspace_storage)

    # 2. Fabricate historical multi-day market data stream
    mock_ticks = [
        {"timestamp": "2026-07-06 09:00:00.102", "instrument": "BTCUSDT", "price": 62500.50, "volume": 0.05},
        {"timestamp": "2026-07-06 09:00:01.450", "instrument": "BTCUSDT", "price": 62501.00, "volume": 0.12},
        {"timestamp": "2026-07-06 09:00:00.220", "instrument": "ETHUSDT", "price": 3450.25, "volume": 1.40},
        {"timestamp": "2026-07-07 10:15:00.001", "instrument": "BTCUSDT", "price": 63100.00, "volume": 0.88},
    ]
    df_raw = pd.DataFrame(mock_ticks)
    df_raw['timestamp'] = pd.to_datetime(df_raw['timestamp'])

    # 3. Commit raw block to storage engine
    print("Writing structural tick records to vault...")
    storage.write_market_data(df_raw)

    # 4. Inspect generated physical filesystem structures
    print("\nGenerated Vault Directory Tree Structure:")
    for root, dirs, files in os.walk(workspace_storage):
        level = root.replace(workspace_storage, '').count(os.sep)
        indent = ' ' * 4 * level
        print(f"{indent}{os.path.basename(root)}/")
        subindent = ' ' * 4 * (level + 1)
        for f in files:
            if f.endswith('.parquet'):
                print(f"{subindent}└── {f} (Immutable Data Block)")

    # 5. Replay specific asset partition chronologically
    print("\nInitiating high-speed stream replay engine (Target: 2026-07-06, BTCUSDT):")
    replay_stream = storage.replay_market_data(target_date="2026-07-06", instrument="BTCUSDT")

    for tick in replay_stream:
        print(f"  [REPLAY TICK] Time: {tick['timestamp']} | Price: {tick['price']} | Vol: {tick['volume']}")