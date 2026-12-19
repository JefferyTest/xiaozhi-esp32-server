import { getServiceUrl } from '../api';
import RequestService from '../httpRequest';

export default {
    // 用量明细分页
    getUsagePage(params, callback) {
        RequestService.sendRequest()
            .url(`${getServiceUrl()}/usage/page`)
            .method('GET')
            .data(params)
            .success((res) => {
                RequestService.clearRequestTime();
                callback(res);
            })
            .networkFail((err) => {
                console.error('获取用量明细失败:', err);
                RequestService.reAjaxFun(() => {
                    this.getUsagePage(params, callback);
                });
            })
            .send();
    },
    // 按模型类型汇总
    getUsageSummary(params, callback) {
        RequestService.sendRequest()
            .url(`${getServiceUrl()}/usage/summary`)
            .method('GET')
            .data(params)
            .success((res) => {
                RequestService.clearRequestTime();
                callback(res);
            })
            .networkFail((err) => {
                console.error('获取用量汇总失败:', err);
                RequestService.reAjaxFun(() => {
                    this.getUsageSummary(params, callback);
                });
            })
            .send();
    },
    // 按日汇总
    getUsageDaily(params, callback) {
        RequestService.sendRequest()
            .url(`${getServiceUrl()}/usage/daily`)
            .method('GET')
            .data(params)
            .success((res) => {
                RequestService.clearRequestTime();
                callback(res);
            })
            .networkFail((err) => {
                console.error('获取按日用量失败:', err);
                RequestService.reAjaxFun(() => {
                    this.getUsageDaily(params, callback);
                });
            })
            .send();
    },
};