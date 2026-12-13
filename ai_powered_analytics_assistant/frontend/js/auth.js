const Auth = {
 async register(data){return apiRequest("/auth/register",{method:"POST",body:JSON.stringify(data)})},
 async login(email,password){const data=await apiRequest("/auth/login",{method:"POST",body:JSON.stringify({email,password})});sessionStorage.setItem("access_token",data.access_token);sessionStorage.setItem("user",JSON.stringify(data.user));return data},
 token(){return sessionStorage.getItem("access_token")},
 requireLogin(){if(!this.token())location.href="login.html"},
 logout(){sessionStorage.clear();location.href="login.html"}
};
document.addEventListener("DOMContentLoaded",()=>{const b=document.querySelector("#logout");if(b)b.addEventListener("click",()=>Auth.logout())});
