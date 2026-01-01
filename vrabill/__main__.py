"""This module append charge colmn and send notification."""

from vrabill.operations import CSVOperation, VRAOperation, Email
from vrabill.db import DB
import configparser
import argparse
import sys
import os
import datetime
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
from vrabill import VERSION


date = datetime.date.today().strftime("%d%B%Y")


def setconfig(file):
    global config
    config = configparser.ConfigParser()
    config.read(file)
    return config


def setloggerdetail(config):
    global LOG
    LOG = logging.getLogger(__name__)
    LOG_DIR = config["setting"]["LOG_DIR"]
    LOG_FILE = config["setting"]["LOG_FILE"]
    ROTATING_FILE_HANDLER_MAXBYTES = 10 * 1000 * 1000  # 10 mbytes
    ROTATING_FILE_HANDLER_BACKUPCOUNT = 5
    Path(LOG_DIR).mkdir(parents=True, exist_ok=True)

    stdout_handler = logging.StreamHandler(sys.stdout)
    file_handler = RotatingFileHandler(
        filename=f"{LOG_DIR}/{LOG_FILE}",
        maxBytes=ROTATING_FILE_HANDLER_MAXBYTES,
        backupCount=ROTATING_FILE_HANDLER_BACKUPCOUNT,
    )

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%m/%d/%Y %H:%M:%S",
        handlers=[file_handler, stdout_handler],
    )
    return LOG


def mail_message(date):
    """Message to be Email.

    Date (datetime): To mentioned the date in the email.

    Return:
        str: the string to mentioned in the message of Mail
    """
    return f"""
        This is a billing report.
        Report generation date : {date}
        """


def vra_env():
    """To create object for VRA operaion.

    Returns:
        VRAOperation: The object for VRA operation
    """
    url = config["setting"]["url"]
    username = config["setting"]["username"]
    password = config["setting"]["password"]
    return VRAOperation(username=username, password=password, url=url)


def check_fileprocessed(db: DB, filename: str) -> bool:
    """This function check in DB, if the file is alredy processed or not.

    Args:
        db (DB): The object to handle db operation
        filename (str): file to check, if it is already processed

    Returns:
        bool: True if processed & false if not processed
    """
    fileinfo = db.getfile(filename)
    if fileinfo:
        return True
    return False


def files_in_dir(source_dir):
    """Chect files in source dir.

    Args:
        source_dir (str): specify the location (path).

    Returns:
        list: list of files present in the directory
    """
    return [f"{source_dir}/{file}" for file in os.listdir(source_dir)]


def fetch_latest_file(file_list):
    latest_file = max(file_list, key=os.path.getctime)
    return latest_file


def search_deploy_id_or_name_in_vm_csv(deployid_or_name, provided_vm_data):
    vms_in_deploy = {}
    for key, value in provided_vm_data.items():
        for tag in value["tags"]:
            tag_value = tag.replace("<", "").replace(">", "").split("-", 1)
            if tag_value[0] not in ["none", "", "-"]:
                if tag_value[1] == deployid_or_name:
                    vms_in_deploy[key] = value
    return vms_in_deploy


def generate_report_comprehensive(deployfilename, vmfilename):
    """The file for which this report need to be generated.

    Args:
        filename (str): file which need to be processed
    """
    csvobj = CSVOperation()
    provided_deploy_data = csvobj.load_deployment_csv(deployfilename)
    provided_vm_data = csvobj.load_vm_info_csv(vmfilename)

    vra = vra_env()
    deploymentidname = vra.filter_deployment_info()
    vm_api = vra.filter_deploymentid_with_vm_info()
    data = [
        [
            "Name",
            "Deletion Time",
            "Summary|Metering|CPU price",
            "Summary|Metering|Memory price",
            "Summary|Metering|Storage price",
            "Summary|Metering|Total price",
            "Virtual Machine",
            "Charge To",
            "billing",
        ]
    ]
    for deploy_name, deploy_value in provided_deploy_data.items():
        row = []
        row.append(deploy_name)
        row.append(deploy_value["delete_time"])
        cpu_price_value = 0 if  deploy_value["cpu_price"] == "-" else float(deploy_value["cpu_price"].replace(',', ''))
        memory_price_value = 0 if  deploy_value["memory_price"] == "-" else float(deploy_value["memory_price"].replace(',', ''))
        storage_price_value = 0 if  deploy_value["storage_price"] == "-" else float(deploy_value["storage_price"].replace(',', ''))
        row.append(cpu_price_value)
        row.append(memory_price_value)
        row.append(storage_price_value)
        total = (
            cpu_price_value
            + memory_price_value
            + storage_price_value
        )
        row.append(total)

        # If the deployment name is not present in the fetched VRA API then check the VM CSV report
        def _fetch_vm_charge_value_from_csv(vms_csv_info):
            charge = []
            VMs = []
            billing = []
            for vm_tmp in vms_csv_info.keys():
                vm_name = vm_tmp.split("___")
                VMs.append(vm_name[0])

            for vm in vms_csv_info.values():
                for tag in vm["tags"]:
                    tag_value = tag.replace("<", "").replace(">", "").split("-", 1)
                    if tag_value[0].strip() == "chargeto":
                        charge.append((tag_value[0], tag_value[1]))
                    if tag_value[0].strip() == "billing":
                        billing.append((tag_value[0].strip(), tag_value[1].strip()))
            charge = "" if len(charge) == 0 else charge
            billing = "" if len(billing) == 0 else billing
            return (VMs, charge, billing)

        if deploy_name in deploymentidname.keys():
            deploy_id = deploymentidname[deploy_name]["id"]
            # If the VM name is not present in the fetched VRA API then check the VM CSV report
            if deploy_id in vm_api.keys():
                LOG.info(f"{deploy_name} will be read from VRA API")
                VMs = []
                charge = []
                billing = []
                vms_of_deployId = vm_api[deploy_id]
                VMs = [i["VM"] for i in vms_of_deployId]
                row.append(VMs)
                for vm in vms_of_deployId:
                    for tag in vm["tags"]:
                        if "chargeto" in tag.values():
                            charge.append(tuple(tag.values()))
                        if "billing" in tag.values():
                            billing.append(tuple(tag.values()))
                charge = "" if len(charge) == 0 else charge
                billing = "" if len(billing) == 0 else billing
                row.append(charge)
                row.append(billing)
            else:
                LOG.info(f"{deploy_name} will be read from CSV: No VM ID from VRA API")
                vms_csv_info = search_deploy_id_or_name_in_vm_csv(
                    deploy_id, provided_vm_data
                )
                if len(vms_csv_info) != 0:
                    VMs, charge, billing = _fetch_vm_charge_value_from_csv(vms_csv_info)
                    row.append(VMs)
                    row.append(charge)
                    row.append(billing)
                else:
                    LOG.info(f"{deploy_name} : {deploy_id} : doesn't have vms")
        else:
            LOG.info(f"{deploy_name} will be read from CSV : No Deploy ID from VRA API")
            vms_csv_info = search_deploy_id_or_name_in_vm_csv(
                deploy_name, provided_vm_data
            )
            if len(vms_csv_info) != 0:
                VMs, charge, billing = _fetch_vm_charge_value_from_csv(vms_csv_info)
                row.append(VMs)
                row.append(charge)
                row.append(billing)
            else:
                LOG.info(f"{deploy_name} : doesn't have deploy id")
        data.append(row)

    COMPREHENSIVE_RECEIVER = config["setting"]["DELIVER_OF_COMPREHENSIVE_TO"]
    COMPREHENSIVE_EMAIL_RECEIVER = COMPREHENSIVE_RECEIVER.split(",")
    deployfilenamebase = os.path.basename(deployfilename)
    deployfnamefile = deployfilenamebase.split(".csv")
    dumppath = config["setting"]["report_dump_location"]
    if os.path.isdir(dumppath):
        completepath = f"{dumppath }/{deployfnamefile[0]}_comprehensive_bill.csv"
        csvobj.write_to_csv(completepath, data)
        mailobj = Email(
            config["setting"]["SMTP_PORT"],
            config["setting"]["SMTP_SERVER"],
            config["setting"]["SMTP_SENDER"],
            config["setting"]["SMTP_PASSWD"],
        )
        subject = f"Report of {date}"
        (success, fail) = mailobj.sending_email(
            config["setting"]["SMTP_SENDER"],
            COMPREHENSIVE_EMAIL_RECEIVER,
            mail_message(date),
            subject,
            completepath,
        )
        LOG.info(f"Mail is successfully sent to : {success}")
        LOG.error(f"Mail failed to deliver : {fail}")
    else:
        LOG.error(f'The folder "{dumppath}" does not exist')


def generate_report_customer(deployfilename, vmfilename):
    """The file for which this report need to be generated.

    Args:
        filename (str): file which need to be processed
    """
    CUSTOMER_RECEIVER = config["setting"]["DELIVER_OF_CUSTOMER_TO"]
    CUSTOMER_EMAIL_RECEIVER = CUSTOMER_RECEIVER.split(",")

    csvobj = CSVOperation()
    provided_deploy_data = csvobj.load_deployment_csv(deployfilename)
    provided_vm_data = csvobj.load_vm_info_csv(vmfilename)

    vra = vra_env()
    deploymentidname = vra.filter_deployment_info()
    vm_api = vra.filter_deploymentid_with_vm_info()
    data = [
        [
            "Name",
            "Deletion Time",
            "Summary|Metering|CPU price",
            "Summary|Metering|Memory price",
            "Summary|Metering|Storage price",
            "Summary|Metering|Total price",
            "Virtual Machine",
            "Charge To",
            "Billing"
        ]
    ]
    for deploy_name, deploy_value in provided_deploy_data.items():
        row = []
        row.append(deploy_name)
        row.append(deploy_value["delete_time"])
        cpu_price_value = 0 if  deploy_value["cpu_price"] == "-" else float(deploy_value["cpu_price"].replace(',', ''))
        memory_price_value = 0 if  deploy_value["memory_price"] == "-" else float(deploy_value["memory_price"].replace(',', ''))
        storage_price_value = 0 if  deploy_value["storage_price"] == "-" else float(deploy_value["storage_price"].replace(',', ''))
        row.append(cpu_price_value)
        row.append(memory_price_value)
        row.append(storage_price_value)
        total = (
            cpu_price_value
            + memory_price_value
            + storage_price_value
        )
        row.append(total)

        # If the deployment name is not present in the fetched VRA API then check the VM CSV report
        def _fetch_vm_charge_value_from_csv(vms_csv_info):
            charge = []
            VMs = []
            billing = []
            for vm_tmp in vms_csv_info.keys():
                vm_name = vm_tmp.split("___")
                VMs.append(vm_name[0])

            for vm in vms_csv_info.values():
                for tag in vm["tags"]:
                    tag_value = tag.replace("<", "").replace(">", "").split("-", 1)
                    if tag_value[0].strip() == "chargeto":
                        charge.append((tag_value[0], tag_value[1]))
                    if tag_value[0].strip() == "billing":
                        billing.append((tag_value[0].strip(), tag_value[1].strip()))
            charge = "" if len(charge) == 0 else charge
            billing = "" if len(billing) == 0 else billing
            return (VMs, charge, billing)

        if deploy_name in deploymentidname.keys():
            deploy_id = deploymentidname[deploy_name]["id"]
            # If the VM name is not present in the fetched VRA API then check the VM CSV report
            if deploy_id in vm_api.keys():
                LOG.info(f"{deploy_name} will be read from VRA API")
                VMs = []
                charge = []
                billing = []
                vms_of_deployId = vm_api[deploy_id]
                VMs = [i["VM"] for i in vms_of_deployId]
                row.append(VMs)
                for vm in vms_of_deployId:
                    for tag in vm["tags"]:
                        if "chargeto" in tag.values():
                            charge.append(tuple(tag.values()))
                        if "billing" in tag.values():
                            billing.append(tuple(tag.values()))
                charge = "" if len(charge) == 0 else charge
                billing = "" if len(billing) == 0 else billing
                row.append(charge)
                row.append(billing)
            else:
                LOG.info(f"{deploy_name} will be read from CSV: No VM ID from VRA API")
                vms_csv_info = search_deploy_id_or_name_in_vm_csv(
                    deploy_id, provided_vm_data
                )
                if len(vms_csv_info) != 0:
                    VMs, charge, billing = _fetch_vm_charge_value_from_csv(vms_csv_info)
                    row.append(VMs)
                    row.append(charge)
                    row.append(billing)
                else:
                    LOG.info(f"{deploy_name} : {deploy_id} : doesn't have vms")
        else:
            LOG.info(f"{deploy_name} will be read from CSV : No Deploy ID from VRA API")
            vms_csv_info = search_deploy_id_or_name_in_vm_csv(
                deploy_name, provided_vm_data
            )
            if len(vms_csv_info) != 0:
                VMs, charge, billing = _fetch_vm_charge_value_from_csv(vms_csv_info)
                row.append(VMs)
                row.append(charge)
                row.append(billing)
            else:
                LOG.info(f"{deploy_name} : doesn't have deploy id")

        billing_list = []
        for _, bill_value in billing:
            billing_list.append(bill_value)

        not_incluse_bill_tags = ["demo", "nocharge", "paas"]

        check_bill_exclude = False
        for exlude_tag in not_incluse_bill_tags:
            if exlude_tag in billing_list:
                check_bill_exclude = True
                break

        if not check_bill_exclude:
            data.append(row)

    deployfilenamebase = os.path.basename(deployfilename)
    deployfnamefile = deployfilenamebase.split(".csv")
    dumppath = config["setting"]["report_dump_location"]
    if os.path.isdir(dumppath):
        completepath = f"{dumppath }/{deployfnamefile[0]}_billing.csv"
        csvobj.write_to_csv(completepath, data)
        mailobj = Email(
            config["setting"]["SMTP_PORT"],
            config["setting"]["SMTP_SERVER"],
            config["setting"]["SMTP_SENDER"],
            config["setting"]["SMTP_PASSWD"],
        )
        subject = f"Report of {date}"
        (success, fail) = mailobj.sending_email(
            config["setting"]["SMTP_SENDER"],
            CUSTOMER_EMAIL_RECEIVER,
            mail_message(date),
            subject,
            completepath,
        )
        LOG.info(f"Mail is successfully sent to : {success}")
        LOG.error(f"Mail failed to deliver : {fail}")
    else:
        LOG.error(f'The folder "{dumppath}" does not exist')


def create_parser():
    parser = argparse.ArgumentParser(
        prog="vrabill", description="VRA Billing report CLI"
    )
    parser.add_argument("-v", "--version", action="version", version=VERSION)
    subparser = parser.add_subparsers(dest="subparser")
    parser_file = subparser.add_parser("file", help="files to read for report")
    parser_file.add_argument(
        "-auto",
        action="store_true",
        help="Auto generate the report by picking latest file",
    )
    parser_file.add_argument(
        "-rt",
        "--report",
        default="customer",
        choices=["comprehensive", "customer"],
        help="type of report",
    )
    parser_file.add_argument(
        "-cf",
        "--configfile",
        required=True,
        type=str,
        help="location of the configuration file",
    )

    file_ops = parser_file.add_subparsers(dest="fileparser")
    file_input_parser = file_ops.add_parser(
        "input", help="Input the source files of VM and Deployment"
    )
    file_input_parser.add_argument(
        "-dpf", "--deploymentfile", type=str, help="location of the deployment file"
    )
    file_input_parser.add_argument(
        "-vmf", "--vmfile", type=str, help="location of the vm file"
    )

    return parser


def parse():
    parser = create_parser()
    known, unknown = parser.parse_known_args()
    if not hasattr(known, "subparser") or known.subparser is None:
        print(f"Please Specified parameters")
        parser.print_help()
        sys.exit()

    if len(unknown) != 0:
        print(f"BAD Specified parameter : {unknown}")
        parser.print_help()
        sys.exit()

    def _check_user_parameters(checker):
        for key, value in checker.items():
            if hasattr(known, key):
                if getattr(known, key) is None:
                    inputval = input(f"{value}:")
                    if key == "report":
                        while inputval.lower() not in ["customer", "comprehensive"]:
                            inputval = input(
                                f'Previous input was wrong : Can be "customer" or "comprehensive" \n {value}:'
                            )
                    setattr(known, key, inputval)
            else:
                print(f'Cannot specify {key} for Subparse "{known.subparser}"')
                parser.print_help()
                break

    checker = {
        "deploymentfile": "Location of the deployment file",
        "vmfile": "Location of the VM file",
        "report": "Type of report [customer / comprehensive]",
    }

    if not known.auto:
        _check_user_parameters(checker)
    return known


def main():
    deplyfilename = None
    vmfilename = None
    listofdeployfiles = None
    listofvmfiles = None

    args = parse()

    config = setconfig(args.configfile)
    LOG = setloggerdetail(config)

    db = DB(config)

    if not args.auto:
        deplyfilename = args.deploymentfile
        vmfilename = args.vmfile

    if args.auto:
        listofdeployfiles = files_in_dir(
            config["setting"]["report_deployment_read_location"]
        )
        listofvmfiles = files_in_dir(config["setting"]["report_vm_read_location"])

    def _report_selection(report, dpyfname, vmfname):
        if report.lower() == "comprehensive":
            generate_report_comprehensive(dpyfname, vmfname)
        elif report.lower() == "customer":
            generate_report_customer(dpyfname, vmfname)

    # listofdeployfiles : None if user provides input otherwise pick the location from config file.
    if listofdeployfiles is None:
        _report_selection(args.report, deplyfilename, vmfilename)
    else:
        latest_deploy_file = fetch_latest_file(listofdeployfiles)
        if not check_fileprocessed(db, latest_deploy_file):
            LOG.info("[Deployment File Going to processed - %s]", latest_deploy_file)
        else:
            LOG.info("[ No Latest Deployment File present to process ]")
            sys.exit()

        latest_vm_file = fetch_latest_file(listofvmfiles)
        if not check_fileprocessed(db, latest_vm_file):
            LOG.info("[VM File Going to processed - %s]", latest_vm_file)
        else:
            LOG.info("[ No Latest VM File present to process ]")
            sys.exit()

        _report_selection(args.report, latest_deploy_file, latest_vm_file)
        db.insertfile(latest_deploy_file, 1)
        db.insertfile(latest_vm_file, 1)
        db.dbclose()


if __name__ == "__main__":
    main()
