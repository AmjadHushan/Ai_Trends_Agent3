from database_stage1 import TrendsDatabaseAgent

class ProgressBarAgent:
    def __init__(self, db_path="trends_stage_db.sqlite"):
        self.db = TrendsDatabaseAgent(db_path=db_path)

    def update_progress(self, percentage, stage_text):
        self.db.update_progress(percentage, stage_text)

