

# AWS EC2 인스턴스 정보 (네트워크 성능 단위를 MB/s로 수정)
aws_vm_instances = [
    {"name": "t2.micro", "cpu": 1, "memory": 1, "price_per_hour": 0.0116, "max_network": 78.125, "disk_io": 100},
    {"name": "t3.micro", "cpu": 2, "memory": 1, "price_per_hour": 0.0104, "max_network": 78.125, "disk_io": 100},  # MB/s
    {"name": "t3.small", "cpu": 2, "memory": 2, "price_per_hour": 0.0208, "max_network": 78.125, "disk_io": 100},
    {"name": "m5.large", "cpu": 2, "memory": 8, "price_per_hour": 0.096, "max_network": 156.25, "disk_io": 500},
    {"name": "m5.xlarge", "cpu": 4, "memory": 16, "price_per_hour": 0.192, "max_network": 156.25, "disk_io": 1000},
    {"name": "c5.large", "cpu": 2, "memory": 4, "price_per_hour": 0.085, "max_network": 156.25, "disk_io": 600},
    {"name": "c5.xlarge", "cpu": 4, "memory": 8, "price_per_hour": 0.17, "max_network": 156.25, "disk_io": 800},
    {"name": "r5.large", "cpu": 2, "memory": 16, "price_per_hour": 0.126, "max_network": 156.25, "disk_io": 1000},
    {"name": "r5.xlarge", "cpu": 4, "memory": 32, "price_per_hour": 0.252, "max_network": 156.25, "disk_io": 1500},
]

# GCP VM 인스턴스 정보 (네트워크 성능 단위를 MB/s로 수정)
gcp_vm_instances = [
    {"name": "e2-micro", "cpu": 2, "memory": 1, "price_per_hour": 0.0076, "max_network": 250, "disk_io": 100},
    {"name": "e2-small", "cpu": 2, "memory": 2, "price_per_hour": 0.0152, "max_network": 250, "disk_io": 100},
    {"name": "n1-standard-2", "cpu": 2, "memory": 7.5, "price_per_hour": 0.095, "max_network": 500, "disk_io": 400},
    {"name": "n2-standard-4", "cpu": 4, "memory": 16, "price_per_hour": 0.2, "max_network": 1000, "disk_io": 600},
    {"name": "n1-highmem-4", "cpu": 4, "memory": 26, "price_per_hour": 0.190, "max_network": 750, "disk_io": 800},
    {"name": "n2-highmem-4", "cpu": 4, "memory": 32, "price_per_hour": 0.260, "max_network": 1000, "disk_io": 1000},
]

# Azure VM 인스턴스 정보 (네트워크 성능 단위를 MB/s로 수정)
azure_vm_instances = [
    {"name": "Standard_B1s", "cpu": 1, "memory": 1, "price_per_hour": 0.012, "max_network": 125, "disk_io": 50},
    {"name": "Standard_B2s", "cpu": 2, "memory": 4, "price_per_hour": 0.05, "max_network": 500, "disk_io": 150},
    {"name": "Standard_D2s_v3", "cpu": 2, "memory": 8, "price_per_hour": 0.096, "max_network": 1000, "disk_io": 400},
    {"name": "Standard_D4s_v3", "cpu": 4, "memory": 16, "price_per_hour": 0.192, "max_network": 1500, "disk_io": 600},
    {"name": "Standard_DS2_v2", "cpu": 2, "memory": 7, "price_per_hour": 0.095, "max_network": 1000, "disk_io": 500},
    {"name": "Standard_E2s_v3", "cpu": 2, "memory": 16, "price_per_hour": 0.133, "max_network": 1500, "disk_io": 700},
    {"name": "Standard_E4s_v3", "cpu": 4, "memory": 32, "price_per_hour": 0.266, "max_network": 2000, "disk_io": 1000},
]
