Details on how the database should look like

We will have different databases for different env, all will be mirroring each other - DEV/UAT/PROD

Dev env:
script_executor_dev
script_executor_uat_testing

Prod env:
script_executor_uat
script_executor_prod

Collections and their layout:
1. scripts_and_intents
    {
        "team":
        "region":
        "script": {
            "script_name":
            "script_location":
            "description":
            "enabled":
            "function_type":
            "output_format":
            "max_run_time":
            "approval_timeout":
            "positional_params":
            "parameters": {
                "script_parameter_1": {
                    "param_name":
                    "param_type":
                    "param_display_name":
                    "param_display_type":
                    "param_mandatory":
                    "param_placeholder":
                    "param_default":
                    "param_desc":
                    "param_regex":
                }
                "script_parameter_2":
                    "param_name":
                    "param_type":
                    "param_display_name":
                    "param_display_type":
                    "param_mandatory":
                    "param_placeholder":
                    "param_default":
                    "param_choices":
            }
            "user_category":
            "operating_system":
            "manual_response_time":
            "is_default_script":
        }
        "intents": {
            "intent_name_1": {
                "category":
                "subcategory":
                "intent_name":
                "intent_desc":
                "form_parameters":
                "param_env_defaults": {
                    "dev": {}
                    "uat": {}
                    "prod": {}
                }
                "manual_response_time":
                "intent_id":
            },
            "intent_name_2": {
                "category":
                "subcategory":
                "intent_name":
                "intent_desc":
                "form_parameters":
                "param_env_defaults": {
                    "dev": {}
                    "uat": {}
                    "prod": {}
                }
                "manual_response_time":
                "intent_id":
            }
        }
        "username":
        "action":
        "created_time":
        "script_id":
        "current_status":
        "deploy_status":
        "user_full_name":
        "version":
        "last_update_time":
        "action_type":
        "source_instance":
    }

2. user_info
    {
        user_name:
        user_teams:
        user_source:
        uset_info: {
            user_email:
            user_full_name:
            user_first_name:
            user_last_name:
            user_email:
            user_ip_addr:
            user_browser:
            user_from_mobile:
            user_platform:
        }
        user_favorites:
    }

3. staging_scripts_and_intents (scripts that are being promoted to upper env)

4. roles
    {
        role:
        purpose:
    }

5. onboarding_approval_requests

6. team_contacts
    {
        team:
        region:
        contact:
        email:
        comments:
    }

7. instances
    {
        instance:
        env:
        env_level:
        workflow:
        host:
        web_port:
        api_port:
        name:
        intents_db:
        private_key_path:
    }

8. teams
    {
        instance:
        team:
        region:
    }

9. isntance_heartbeats
    {
        isntance:
        last_updated:
        timestamp:
    }

10. envs
    {
        env:
        name:
    }

11. intent_audit
    {
        team:
        lob:
        approval_request_reason:
        approval_status:
        approval_time:
        approver:
        approver_name:
        audit_timeline: {
            intent_receive_time:
            last_upd_time:
            form_request_time:
            intent_response_time:
            form_response_time:
            cmd_invoke_time:
            cmd_completed_time:
        }
        audit_type:
        category:
        command_info: {
            script_name:
            script_host:
            script_dir:
            positional:
            script_timeout:
            cmd_output_format:
            runtime_user:
            func_type:
            params: [
                {
                    "param_name":
                    "param_type":
                    "param_display_name":
                    "param_display_type":
                    "param_max_length":
                    "param_placeholder":
                    "param_mandatory":
                    "param_default":
                    "param_desc":
                    "param_regex":
                    "param_id":
                }
            ]
        }
        command_status:
        command_to_run:
        intent:
        intent_desc:
        output_payload: {
            status_code:
            status_test:
            error_message:
            output_message:
            output_message_format:
        }
        params_dict:
        params_str:
        request_time:
        request_type:
        requestor:
        requestor_name:
        subcategory:
        intent_id:
        script_id:
        ulid:
        platform:
        operating_system:
    }