# Example user configuration file
known_user_names = {
    'Example User': {
        'full_name': 'Example Full Name',
        'call_name': 'Example',
        'arpa_id': 'E001',
        'public0x': '0x0000000000000000000000000000000000000000',
        'db_params': {
            'dbname': 'example_db',
            'user': 'example_user',
            'password': 'example_pass',
            'host': 'localhost',
            'port': '5432',
            'options': '-c client_encoding=UTF8'
        },
        'picture': r'path/to/picture.jpg',
        'mail': 'example@example.com',
        'soul_sig': [
            "Example signature line 1",
            "Example signature line 2"
        ]
    }
}