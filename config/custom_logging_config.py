import os
import json
import logging
from datetime import datetime
from airflow.utils.log.secrets_masker import SecretsMasker
from copy import deepcopy

LOGGING_BASE_DIR = os.path.expanduser("~/airflow/logs")

class JSONFormatter(logging.Formatter):
    """Custom JSON formatter that includes all values in the record."""
    
    def __init__(self):
        super().__init__()
        self._secrets_masker = SecretsMasker()
    
    def format(self, record):
        log_data = {}

        log_data['time'] = datetime.fromtimestamp(record.created).isoformat()
        log_data['name'] = record.name
        log_data['level'] = record.levelname
        log_data['message'] = self._secrets_masker.redact(record.getMessage())
        
        if 'airflow.webserver' in record.name:
            log_data['component'] = 'webserver'
        elif 'airflow.scheduler' in record.name:
            log_data['component'] = 'scheduler'
        elif 'airflow.task' in record.name:
            log_data['component'] = 'task'
        
        task_attrs = ['dag_id', 'task_id', 'execution_date', 'try_number', 'run_id']
        for attr in task_attrs:
            if hasattr(record, attr):
                log_data[attr] = str(getattr(record, attr))
        
        if record.exc_info:
            log_data['exception'] = {
                'type': record.exc_info[0].__name__,
                'value': self._secrets_masker.redact(str(record.exc_info[1])),
            }
        
        return json.dumps(log_data)

def get_daily_log_path():
    today = datetime.now().strftime("%Y-%m-%d")
    filename = f"airflow-log-{today}.json"
    
    os.makedirs(LOGGING_BASE_DIR, exist_ok=True)
    
    return os.path.join(LOGGING_BASE_DIR, filename)

class DailyJSONFileHandler(logging.FileHandler):
    """Handler that uses a dynamic filename based on the current date"""
    
    def __init__(self, *args, **kwargs):
        kwargs['mode'] = kwargs.get('mode', 'a')
        super().__init__(get_daily_log_path(), *args, **kwargs)
        self.baseFilename = get_daily_log_path()
        self.last_date = datetime.now().date()
    
    def emit(self, record):
        current_date = datetime.now().date()
        if current_date != self.last_date:
            self.close()
            self.baseFilename = get_daily_log_path()
            self._open()
            self.last_date = current_date
        
        super().emit(record)

def get_airflow_logger_config():
    """Get Airflow's default logging config and modify it"""
    from airflow.config_templates.airflow_local_settings import DEFAULT_LOGGING_CONFIG
    
    config = deepcopy(DEFAULT_LOGGING_CONFIG)
    
    config['formatters']['json'] = {
        '()': JSONFormatter,
    }
    
    config['handlers']['daily_json_file'] = {
        'class': f'{__name__}.DailyJSONFileHandler',
        'formatter': 'json',
    }
    
    for logger_name in ['airflow.webserver', 'airflow.scheduler']:
        if logger_name not in config['loggers']:
            config['loggers'][logger_name] = {
                'handlers': ['console'],
                'level': 'INFO',
                'propagate': False,
            }
    
    logger_names = [
        'root', 
        'airflow', 
        'airflow.task', 
        'airflow.webserver', 
        'airflow.scheduler',
        'airflow.processor'
    ]
    
    for logger_name in logger_names:
        if logger_name in config['loggers']:
            if 'handlers' not in config['loggers'][logger_name]:
                config['loggers'][logger_name]['handlers'] = []
            if 'daily_json_file' not in config['loggers'][logger_name]['handlers']:
                config['loggers'][logger_name]['handlers'].append('daily_json_file')
    
    return config

LOGGING_CONFIG = get_airflow_logger_config()