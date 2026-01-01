# Billing Report Notification

This script will read the csv file located at the source location and append the "VM names" and "tags" entitled for the deployments of the VRA and deliver a Email to specified users.

If required - user can execute the script for any [specific file](#execution-option)

### Sources of Information

1. CSV file with monthly information
2. VRA API

### Configuration of the script

1. Create the config install on the system as specified in config.ini.dummy
2. configure the parameters in config.ini

```
[setting]
url = https://VRAURL
username = vraapi
password = ****
DB_create_location = /home/im530/script/
report_vm_read_location = /reports/VRA/source/vm
report_deployment_read_location = /reports/VRA/source/deployment
report_dump_location = /reports/VRA/DUMP
LOG_DIR = /reports/VRA/LOG
LOG_FILE = vralogs.log
SMTP_PORT = 587
SMTP_SERVER = SMTP_SERVER_IP
SMTP_SENDER = smtp.gmail.com
SMTP_PASSWD = ""
DELIVER_OF_CUSTOMER_TO = imajan0001@gmail.com
DELIVER_OF_COMPREHENSIVE_TO = imajan0001@gmail.com

3. Replace the placeholders in config.ini


```

# Type of report

There are 2 type of reports :-

- comprehensive:

        This will fetch information regarding all the VMs in the deployment.csv file.

- customer:

        This will exclude the information of the deployments whose VM does contains tags with the key words like "demo" and "nocharge"

### Execution option

1. To scan a source folder for latest file in the VM and Deployment

```

> python -m vrabill file -cf <configfile> -rt {comprehensive,customer} -auto

```

**NOTE :** sqlite db is utilized to differentiate between the processed and yet to be processed file

2. To process specific file but this will not update sqlite DB. Therefore, if the file is located at the source location then it will be utilized for next.

a. User can provide options to execute the script

```

> python -m  vrabill file -cf <configfile> -rt {comprehensive,customer} input -dpf <deployment_filename> -vmf <vm_filename>

```

b. If user does not provide options to execute the script then it prompt will ask user

```

>python -m   vra-bill file -cf <configfile> input
> Location of the deployment file:./source/deployment/7-14-23 IaaS Full Monthly Deployment Billing IaaS - All Deployments.csv
> Location of the VM file:./source/VM/7-14-23 VMs Info Monthly vSphere World.csv
> Type of report [customer / comprehensive]:comprehensive

```

```

```
